// SPDX-License-Identifier: GPL-2.0-only
/*
 * STMicroelectronics FTS1BA90A touchscreen (Galaxy Tab S9+, SM-X810).
 *
 * Samsung pairs this ST controller with its own host protocol, which is
 * neither mainline stmfts's FTS4 nor the FTS5 series: events are 16 bytes,
 * read with 0x60 (first event) and 0x61 (the rest), in Samsung's common
 * "sec_ts" coordinate layout.  Everything here was recovered from the
 * shipped X810 module stm_ts_fts1b90a.ko (fts_systemreset,
 * fts_wait_for_ready, fts_set_scanmode, fts_interrupt_handler); see
 * docs/touchscreen.md.
 *
 * The controller boots its own flash firmware (v0x0016 on the owner's
 * unit); this driver never updates it.
 */

#include <linux/delay.h>
#include <linux/i2c.h>
#include <linux/input.h>
#include <linux/input/mt.h>
#include <linux/input/touchscreen.h>
#include <linux/interrupt.h>
#include <linux/completion.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/pm_wakeup.h>
#include <linux/regulator/consumer.h>
#include <linux/workqueue.h>

#include <drm/drm_panel.h>

#define FTS_CMD_READ_ONE_EVENT		0x60
#define FTS_CMD_READ_ALL_EVENT		0x61
#define FTS_CMD_CLEAR_ALL_EVENT		0x62
#define FTS_CMD_READ_CHIP_ID		0x22
#define FTS_CMD_SET_SCAN_MODE		0xa0
#define FTS_SCAN_MODE_ACTIVE		0x00
#define FTS_SCAN_MULTI_TOUCH		0x01

#define FTS_EVENT_SIZE			16
#define FTS_MAX_LEFT_EVENTS		31
#define FTS_MAX_FINGERS			10

/* event[0] bits 1:0 */
#define FTS_EID_COORDINATE		0
#define FTS_EID_STATUS			1
/* event[0] bits 7:6 of a coordinate event */
#define FTS_ACTION_PRESS		1
#define FTS_ACTION_MOVE			2
#define FTS_ACTION_RELEASE		3
/* Samsung touch types */
#define FTS_TTYPE_PALM			5

/*
 * Low-power gestures, from Samsung's stm_ts (aot_enable, fts_stop_device,
 * fts_set_opmode, the gesture branch of fts_interrupt_handler):
 *  - "sponge" parameters are written as AA <offset hi> <offset lo> <data>
 *    and announced with C0 <offset hi> <offset lo>; offset 0 is the
 *    low-power flag byte, bit 5 double tap to wake;
 *  - 31 01 puts the controller into its low-power mode, 31 00 back;
 *  - a gesture is event id 2 with bits 7:6 = 1 (Samsung feature), bits 5:2
 *    its type (1: wake-up gestures) and event[1] the gesture (1: double tap).
 */
#define FTS_CMD_SPONGE_WRITE		0xaa
#define FTS_CMD_SPONGE_NOTIFY		0xc0
#define FTS_SPONGE_LP_FLAG		0x0000
#define FTS_LP_DOUBLE_TAP		BIT(5)
#define FTS_CMD_SET_OPMODE		0x31
#define FTS_OPMODE_NORMAL		0x00
#define FTS_OPMODE_LOWPOWER		0x01
#define FTS_EID_GESTURE			2
#define FTS_GESTURE_SAMSUNG		1
#define FTS_GESTURE_TYPE_WAKEUP		1
#define FTS_GESTURE_DOUBLE_TAP		1

/* fts_wait_for_ready: status event, info type, id 0 */
#define FTS_READY_MASK			0x3c
#define FTS_READY_VALUE			0x08
#define FTS_ERROR_EVENT			0xf3
#define FTS_READY_TRIES			151
#define FTS_READY_POLL_MS		20

static const char * const fts_supplies[] = { "vdd", "avdd" };

/*
 * Under-display fingerprint (FOD) contact, with the same sysfs ABI as the
 * X910's Goodix patch (support-goodix-samsung-fod.patch, now only in git
 * history) so libfprint's EL721 driver can use either touch controller: fod_rect takes a raw-coordinate
 * rectangle, fod_enable arms it, and fod_state reports
 * "<idle|pressed|released> x y sequence".  The contact is derived from the
 * ordinary coordinate events, as the Goodix patch does for firmware without
 * the dedicated gesture; a contact that starts inside the rectangle is kept
 * out of the input stream until it is lifted.
 */
enum fts_fod_state {
	FTS_FOD_IDLE,
	FTS_FOD_PRESSED,
	FTS_FOD_RELEASED,
};

struct fts_ts {
	struct i2c_client *client;
	struct input_dev *input;
	struct touchscreen_properties prop;
	struct regulator_bulk_data supplies[ARRAY_SIZE(fts_supplies)];
	u8 events[FTS_EVENT_SIZE * (FTS_MAX_LEFT_EVENTS + 1)];

	struct mutex fod_lock;
	bool fod_enabled;
	bool fod_rect_valid;
	u16 fod_rect[4];
	enum fts_fod_state fod_state;
	u16 fod_x, fod_y;
	u64 fod_sequence;
	unsigned long fod_slots;

	/* system sleep, see fts_suspend() */
	struct work_struct resume_work;
	bool powered_off;

	/* double tap to wake, see fts_suspend() */
	struct input_dev *gestures;
	struct completion resumed;
	bool lowpower;

	/* high_sensitivity changed: send the touch function mask */
	struct work_struct function_work;

	/* display off while awake, see fts_panel_disabling() */
	struct drm_panel_follower follower;
	bool panel_off;
	bool scan_off;
};

/* Log every touch-controller event (for low-power mode bring-up). */
static bool lp_debug;
module_param(lp_debug, bool, 0644);
MODULE_PARM_DESC(lp_debug, "log every controller event");

static int fts_read(struct fts_ts *ts, u8 cmd, u8 *buf, size_t len)
{
	struct i2c_msg msg[2] = {
		{ .addr = ts->client->addr, .len = 1, .buf = &cmd },
		{ .addr = ts->client->addr, .flags = I2C_M_RD, .len = len, .buf = buf },
	};
	int ret = i2c_transfer(ts->client->adapter, msg, ARRAY_SIZE(msg));

	if (ret == ARRAY_SIZE(msg))
		return 0;
	return ret < 0 ? ret : -EIO;
}

static int fts_write(struct fts_ts *ts, const u8 *buf, size_t len)
{
	int ret = i2c_master_send(ts->client, buf, len);

	if (ret == len)
		return 0;
	return ret < 0 ? ret : -EIO;
}

/* Hardware register write 0x20000024 = 0x81: the stock fts_systemreset. */
static int fts_system_reset(struct fts_ts *ts)
{
	static const u8 reset[] = { 0xfa, 0x20, 0x00, 0x00, 0x24, 0x81 };

	return fts_write(ts, reset, sizeof(reset));
}

static int fts_wait_for_ready(struct fts_ts *ts)
{
	u8 ev[FTS_EVENT_SIZE];
	int i, ret;

	for (i = 0; i < FTS_READY_TRIES; i++) {
		ret = fts_read(ts, FTS_CMD_READ_ONE_EVENT, ev, sizeof(ev));
		if (!ret) {
			if ((ev[0] & FTS_READY_MASK) == FTS_READY_VALUE && !ev[1])
				return 0;
			if (ev[0] == FTS_ERROR_EVENT)
				dev_warn(&ts->client->dev,
					 "error event while waiting: %*ph\n",
					 8, ev);
		}
		msleep(FTS_READY_POLL_MS);
	}
	return -ETIMEDOUT;
}

static int fts_write_sponge(struct fts_ts *ts, u16 offset, const u8 *data, size_t len)
{
	u8 cmd[3 + 4];
	int ret;

	if (len > sizeof(cmd) - 3)
		return -EINVAL;
	cmd[0] = FTS_CMD_SPONGE_WRITE;
	cmd[1] = offset >> 8;
	cmd[2] = offset & 0xff;
	memcpy(cmd + 3, data, len);
	ret = fts_write(ts, cmd, 3 + len);
	if (ret)
		return ret;
	cmd[0] = FTS_CMD_SPONGE_NOTIFY;
	return fts_write(ts, cmd, 3);
}

static int fts_set_opmode(struct fts_ts *ts, u8 mode)
{
	u8 cmd[] = { FTS_CMD_SET_OPMODE, mode };

	return fts_write(ts, cmd, sizeof(cmd));
}

static int fts_set_scan(struct fts_ts *ts, bool on)
{
	u8 cmd[] = { FTS_CMD_SET_SCAN_MODE, FTS_SCAN_MODE_ACTIVE,
		     on ? FTS_SCAN_MULTI_TOUCH : 0 };

	return fts_write(ts, cmd, sizeof(cmd));
}

static int fts_write_functions(struct fts_ts *ts);

static int fts_start(struct fts_ts *ts)
{
	struct device *dev = &ts->client->dev;
	static const u8 clear = FTS_CMD_CLEAR_ALL_EVENT;
	u8 id[5];
	int ret, try;

	for (try = 0; try < 3; try++) {
		ret = fts_system_reset(ts);
		if (!ret)
			ret = fts_wait_for_ready(ts);
		if (!ret)
			break;
		dev_warn(dev, "reset attempt %d failed: %d\n", try + 1, ret);
	}
	if (ret)
		return ret;

	if (!fts_read(ts, FTS_CMD_READ_CHIP_ID, id, sizeof(id)))
		dev_info(dev, "chip id %*ph\n", (int)sizeof(id), id);

	ret = fts_write(ts, &clear, 1);
	if (ret)
		return ret;

	fts_write_functions(ts);
	return fts_set_scan(ts, true);
}

/*
 * Touch functions (stock fts_set_touch_function: 0x30 + a 16-bit mask, little
 * endian).  The stock driver sets 0x61 at probe; Android's "Touch
 * sensitivity" switch (sec_cmd glove_mode, for screen protectors and gloves)
 * adds BIT(3).  This driver used to leave the controller's power-on mask.
 */
#define FTS_CMD_SET_FUNCTION		0x30
#define FTS_FUNCTION_DEFAULT		0x0061
#define FTS_FUNCTION_GLOVE		BIT(3)

static struct fts_ts *fts_instance;
static bool high_sensitivity;

static int fts_write_functions(struct fts_ts *ts)
{
	u16 mask = FTS_FUNCTION_DEFAULT |
		   (READ_ONCE(high_sensitivity) ? FTS_FUNCTION_GLOVE : 0);
	const u8 buf[] = { FTS_CMD_SET_FUNCTION, mask & 0xff, mask >> 8 };
	int ret = fts_write(ts, buf, sizeof(buf));

	if (ret)
		dev_warn(&ts->client->dev, "cannot set touch functions %#x: %d\n", mask, ret);
	return ret;
}

static void fts_function_work(struct work_struct *work)
{
	struct fts_ts *ts = container_of(work, struct fts_ts, function_work);

	/* asleep or powered off: sent again when it starts scanning */
	if (!ts->powered_off && !READ_ONCE(ts->lowpower) && !ts->scan_off)
		fts_write_functions(ts);
}

static int high_sensitivity_set(const char *val, const struct kernel_param *kp)
{
	int ret = param_set_bool(val, kp);
	struct fts_ts *ts = READ_ONCE(fts_instance);

	if (!ret && ts)
		schedule_work(&ts->function_work);
	return ret;
}

static const struct kernel_param_ops high_sensitivity_ops = {
	.set = high_sensitivity_set,
	.get = param_get_bool,
};
module_param_cb(high_sensitivity, &high_sensitivity_ops, &high_sensitivity, 0644);
MODULE_PARM_DESC(high_sensitivity,
		 "Increased touch sensitivity, for screen protectors and gloves (Android's Touch sensitivity)");

/* True when this contact belongs to the fingerprint target. */
static bool fts_fod_filter(struct fts_ts *ts, unsigned int tid,
			   unsigned int action, u16 x, u16 y)
{
	bool suppress = false, notify = false;

	mutex_lock(&ts->fod_lock);
	if (!ts->fod_enabled)
		goto out;

	if (action == FTS_ACTION_RELEASE) {
		suppress = test_and_clear_bit(tid, &ts->fod_slots);
		if (suppress) {
			ts->fod_state = FTS_FOD_RELEASED;
			ts->fod_x = x;
			ts->fod_y = y;
			ts->fod_sequence++;
			notify = true;
		}
		goto out;
	}

	if (action == FTS_ACTION_PRESS && ts->fod_rect_valid &&
	    x >= ts->fod_rect[0] && x <= ts->fod_rect[2] &&
	    y >= ts->fod_rect[1] && y <= ts->fod_rect[3] &&
	    !test_and_set_bit(tid, &ts->fod_slots)) {
		ts->fod_state = FTS_FOD_PRESSED;
		ts->fod_x = x;
		ts->fod_y = y;
		ts->fod_sequence++;
		notify = true;
	}
	suppress = test_bit(tid, &ts->fod_slots);
out:
	mutex_unlock(&ts->fod_lock);
	if (notify)
		sysfs_notify(&ts->client->dev.kobj, NULL, "fod_state");
	return suppress;
}

static void fts_report(struct fts_ts *ts, const u8 *ev)
{
	unsigned int tid = (ev[0] >> 2) & 0x0f;
	unsigned int action = ev[0] >> 6;
	unsigned int x = (ev[1] << 4) | (ev[3] >> 4);
	unsigned int y = (ev[2] << 4) | (ev[3] & 0x0f);
	unsigned int ttype = ((ev[6] >> 6) << 2) | (ev[7] >> 6);
	unsigned int z = ev[6] & 0x3f;

	if (tid >= FTS_MAX_FINGERS)
		return;

	if (fts_fod_filter(ts, tid, action, x, y))
		return;

	input_mt_slot(ts->input, tid);
	if (action == FTS_ACTION_RELEASE) {
		input_mt_report_slot_inactive(ts->input);
		return;
	}
	if (action != FTS_ACTION_PRESS && action != FTS_ACTION_MOVE)
		return;

	input_mt_report_slot_state(ts->input,
				   ttype == FTS_TTYPE_PALM ? MT_TOOL_PALM :
				   MT_TOOL_FINGER, true);
	touchscreen_report_pos(ts->input, &ts->prop, x, y, true);
	input_report_abs(ts->input, ABS_MT_TOUCH_MAJOR, ev[4]);
	input_report_abs(ts->input, ABS_MT_TOUCH_MINOR, ev[5]);
	input_report_abs(ts->input, ABS_MT_PRESSURE, z);
}

static void fts_gesture(struct fts_ts *ts, const u8 *ev)
{
	if (ev[0] >> 6 != FTS_GESTURE_SAMSUNG ||
	    ((ev[0] >> 2) & 0x0f) != FTS_GESTURE_TYPE_WAKEUP ||
	    ev[1] != FTS_GESTURE_DOUBLE_TAP || !ts->gestures)
		return;
	pm_wakeup_event(&ts->client->dev, 0);
	input_report_key(ts->gestures, KEY_WAKEUP, 1);
	input_sync(ts->gestures);
	input_report_key(ts->gestures, KEY_WAKEUP, 0);
	input_sync(ts->gestures);
}

static irqreturn_t fts_irq(int irq, void *data)
{
	struct fts_ts *ts = data;
	unsigned int left, i;
	int ret;

	/*
	 * In low-power mode the IRQ wakes the system and can run before the
	 * I2C controller has resumed: wait for this device's resume, as
	 * Samsung's fts_handler_wait_resume_work does.
	 */
	if (READ_ONCE(ts->lowpower) &&
	    !wait_for_completion_timeout(&ts->resumed, msecs_to_jiffies(1000)))
		return IRQ_HANDLED;

	ret = fts_read(ts, FTS_CMD_READ_ONE_EVENT, ts->events, FTS_EVENT_SIZE);
	if (ret)
		return IRQ_HANDLED;

	left = min_t(unsigned int, ts->events[7] & 0x3f, FTS_MAX_LEFT_EVENTS);
	if (left && fts_read(ts, FTS_CMD_READ_ALL_EVENT,
			     ts->events + FTS_EVENT_SIZE, left * FTS_EVENT_SIZE))
		left = 0;

	for (i = 0; i <= left; i++) {
		const u8 *ev = ts->events + i * FTS_EVENT_SIZE;

		if (READ_ONCE(lp_debug))
			dev_info(&ts->client->dev, "event %*ph\n", 8, ev);

		if ((ev[0] & 0x03) == FTS_EID_COORDINATE)
			fts_report(ts, ev);
		else if ((ev[0] & 0x03) == FTS_EID_GESTURE)
			fts_gesture(ts, ev);
	}

	input_mt_sync_frame(ts->input);
	input_sync(ts->input);
	return IRQ_HANDLED;
}

static ssize_t fod_enable_show(struct device *dev,
			       struct device_attribute *attr, char *buf)
{
	struct fts_ts *ts = dev_get_drvdata(dev);

	return sysfs_emit(buf, "%u\n", READ_ONCE(ts->fod_enabled));
}

static ssize_t fod_enable_store(struct device *dev,
				struct device_attribute *attr,
				const char *buf, size_t count)
{
	struct fts_ts *ts = dev_get_drvdata(dev);
	bool enable;
	int error;

	error = kstrtobool(buf, &enable);
	if (error)
		return error;

	mutex_lock(&ts->fod_lock);
	if (enable != ts->fod_enabled) {
		ts->fod_enabled = enable;
		if (!enable) {
			ts->fod_slots = 0;
			ts->fod_state = FTS_FOD_IDLE;
			ts->fod_x = 0;
			ts->fod_y = 0;
			ts->fod_sequence++;
		}
	}
	mutex_unlock(&ts->fod_lock);
	if (!enable)
		sysfs_notify(&dev->kobj, NULL, "fod_state");
	return count;
}
static DEVICE_ATTR_ADMIN_RW(fod_enable);

static ssize_t fod_rect_show(struct device *dev,
			     struct device_attribute *attr, char *buf)
{
	struct fts_ts *ts = dev_get_drvdata(dev);
	ssize_t count;

	mutex_lock(&ts->fod_lock);
	count = sysfs_emit(buf, "%u %u %u %u\n", ts->fod_rect[0],
			   ts->fod_rect[1], ts->fod_rect[2], ts->fod_rect[3]);
	mutex_unlock(&ts->fod_lock);
	return count;
}

static ssize_t fod_rect_store(struct device *dev,
			      struct device_attribute *attr,
			      const char *buf, size_t count)
{
	struct fts_ts *ts = dev_get_drvdata(dev);
	unsigned int v[4];
	int i;

	if (sscanf(buf, "%u %u %u %u", &v[0], &v[1], &v[2], &v[3]) != 4)
		return -EINVAL;
	for (i = 0; i < 4; i++)
		if (v[i] > U16_MAX)
			return -ERANGE;
	if (v[0] >= v[2] || v[1] >= v[3])
		return -EINVAL;

	mutex_lock(&ts->fod_lock);
	for (i = 0; i < 4; i++)
		ts->fod_rect[i] = v[i];
	ts->fod_rect_valid = true;
	mutex_unlock(&ts->fod_lock);
	return count;
}
static DEVICE_ATTR_ADMIN_RW(fod_rect);

static ssize_t fod_state_show(struct device *dev,
			      struct device_attribute *attr, char *buf)
{
	static const char *const names[] = {
		[FTS_FOD_IDLE] = "idle",
		[FTS_FOD_PRESSED] = "pressed",
		[FTS_FOD_RELEASED] = "released",
	};
	struct fts_ts *ts = dev_get_drvdata(dev);
	ssize_t count;

	mutex_lock(&ts->fod_lock);
	count = sysfs_emit(buf, "%s %u %u %llu\n", names[ts->fod_state],
			   ts->fod_x, ts->fod_y,
			   (unsigned long long)ts->fod_sequence);
	mutex_unlock(&ts->fod_lock);
	return count;
}
static DEVICE_ATTR_RO(fod_state);

static struct attribute *fts_attrs[] = {
	&dev_attr_fod_enable.attr,
	&dev_attr_fod_rect.attr,
	&dev_attr_fod_state.attr,
	NULL,
};
ATTRIBUTE_GROUPS(fts);

static void fts_power_off(void *data)
{
	struct fts_ts *ts = data;

	WRITE_ONCE(fts_instance, NULL);
	cancel_work_sync(&ts->function_work);
	cancel_work_sync(&ts->resume_work);
	if (!ts->powered_off)
		regulator_bulk_disable(ARRAY_SIZE(ts->supplies), ts->supplies);
}

/*
 * The controller keeps scanning through system sleep unless it is powered
 * down, and its IRQ then fires into a suspended I2C controller ("error
 * turning SE resources" from geni_i2c).  With sleep_power_off both supplies
 * are switched off for system sleep and the controller is reset and
 * restarted at resume, as at probe.  The restart runs from a work item so a
 * slow controller does not hold up resume.  Under test; default off.
 */
static bool sleep_power_off;
module_param(sleep_power_off, bool, 0644);
MODULE_PARM_DESC(sleep_power_off,
		 "Power the controller off for system sleep (default: off, under test)");

/*
 * Double tap to wake: for system sleep the controller stays powered in its
 * low-power mode with only the double-tap gesture armed, and its IRQ wakes
 * the system; a double tap is reported as KEY_WAKEUP.  Takes precedence over
 * sleep_power_off (the controller must stay on).  Default off.
 */
static bool double_tap_wake;
module_param(double_tap_wake, bool, 0644);
MODULE_PARM_DESC(double_tap_wake,
		 "Wake the system with a double tap on the screen (default: off)");

/*
 * Read and drop whatever the controller has queued, with its IRQ off: in
 * low-power mode the level-triggered IRQ is a wake source, and any event
 * left in the queue keeps it asserted and wakes the system at once.  The
 * mode change queues events of its own (command echoes; with the display
 * already off, as it is by the time Linux suspends, also an f3 c2 error
 * event, which Android avoids by entering low-power mode before the panel
 * turns off).  An empty queue reads as zeros.
 */
static void fts_drain_events(struct fts_ts *ts)
{
	u8 ev[FTS_EVENT_SIZE];
	int i;

	for (i = 0; i < 32; i++) {
		if (fts_read(ts, FTS_CMD_READ_ONE_EVENT, ev, sizeof(ev)) || !ev[0])
			return;
		if (READ_ONCE(lp_debug))
			dev_info(&ts->client->dev, "drained %*ph\n", 8, ev);
	}
}

static int fts_enter_lowpower(struct fts_ts *ts)
{
	struct device *dev = &ts->client->dev;
	const u8 flag = FTS_LP_DOUBLE_TAP;
	int ret;

	disable_irq(ts->client->irq);
	ret = fts_write_sponge(ts, FTS_SPONGE_LP_FLAG, &flag, 1);
	if (!ret)
		ret = fts_set_opmode(ts, FTS_OPMODE_LOWPOWER);
	if (ret) {
		enable_irq(ts->client->irq);
		dev_warn(dev, "cannot enter low-power mode: %d\n", ret);
		return ret;
	}
	/* Echoes and the display-off error arrive within a few ms; allow 100. */
	msleep(50);
	fts_drain_events(ts);
	msleep(50);
	fts_drain_events(ts);
	reinit_completion(&ts->resumed);
	WRITE_ONCE(ts->lowpower, true);
	enable_irq(ts->client->irq);
	enable_irq_wake(ts->client->irq);
	return 0;
}

static void fts_leave_lowpower(struct fts_ts *ts)
{
	struct device *dev = &ts->client->dev;
	int ret;

	disable_irq_wake(ts->client->irq);
	WRITE_ONCE(ts->lowpower, false);
	complete_all(&ts->resumed);
	ret = fts_set_opmode(ts, FTS_OPMODE_NORMAL);
	if (!ret)
		fts_write_functions(ts);
	if (!ret)
		ret = fts_set_scan(ts, true);
	if (ret)
		dev_warn(dev, "cannot leave low-power mode: %d\n", ret);
}

static int fts_power_on(struct fts_ts *ts)
{
	int ret;

	/* io (vdd) before analog (avdd), as Samsung's power sequence does. */
	ret = regulator_enable(ts->supplies[0].consumer);
	if (ret)
		return ret;
	ret = regulator_enable(ts->supplies[1].consumer);
	if (ret) {
		regulator_disable(ts->supplies[0].consumer);
		return ret;
	}
	msleep(20);
	return 0;
}

static void fts_resume_work(struct work_struct *work)
{
	struct fts_ts *ts = container_of(work, struct fts_ts, resume_work);
	struct device *dev = &ts->client->dev;
	int ret;

	if (!ts->powered_off)
		return;
	ret = fts_power_on(ts);
	if (ret) {
		dev_err(dev, "cannot power on after sleep: %d\n", ret);
		return;
	}
	ts->powered_off = false;
	ret = fts_start(ts);
	if (ret)
		dev_err(dev, "controller did not come back after sleep: %d\n", ret);
	enable_irq(ts->client->irq);
}

static int fts_suspend(struct device *dev)
{
	struct fts_ts *ts = dev_get_drvdata(dev);
	int i;

	flush_work(&ts->resume_work);
	if (ts->powered_off)
		return 0;
	if (ts->lowpower) {
		/* Display off already: stay; the IRQ waits for the resume again. */
		reinit_completion(&ts->resumed);
		return 0;
	}
	if (READ_ONCE(double_tap_wake)) {
		/* Contacts in progress end here, as with the power off below. */
		for (i = 0; i < FTS_MAX_FINGERS; i++) {
			input_mt_slot(ts->input, i);
			input_mt_report_slot_inactive(ts->input);
		}
		input_mt_sync_frame(ts->input);
		input_sync(ts->input);
		if (!fts_enter_lowpower(ts))
			return 0;
		/* Fall back to the usual behaviour if the controller refused. */
	}
	if (!READ_ONCE(sleep_power_off))
		return 0;

	disable_irq(ts->client->irq);

	/* Contacts in progress end here; the controller forgets them. */
	for (i = 0; i < FTS_MAX_FINGERS; i++) {
		input_mt_slot(ts->input, i);
		input_mt_report_slot_inactive(ts->input);
	}
	input_mt_sync_frame(ts->input);
	input_sync(ts->input);
	mutex_lock(&ts->fod_lock);
	if (ts->fod_slots) {
		ts->fod_slots = 0;
		ts->fod_state = FTS_FOD_RELEASED;
		ts->fod_sequence++;
	}
	mutex_unlock(&ts->fod_lock);

	/* analog before io, the reverse of power-on */
	regulator_disable(ts->supplies[1].consumer);
	regulator_disable(ts->supplies[0].consumer);
	ts->powered_off = true;
	return 0;
}

static int fts_resume(struct device *dev)
{
	struct fts_ts *ts = dev_get_drvdata(dev);

	if (READ_ONCE(ts->lowpower)) {
		if (ts->panel_off)
			complete_all(&ts->resumed);	/* display still off: stay */
		else
			fts_leave_lowpower(ts);
	}
	if (ts->powered_off)
		schedule_work(&ts->resume_work);
	return 0;
}

static DEFINE_SIMPLE_DEV_PM_OPS(fts_pm_ops, fts_suspend, fts_resume);

/*
 * Display off while the system stays awake: without this the controller
 * kept scanning at full rate behind a dark panel, interrupting ~6 times a
 * second, which kept its I2C controller (and the XO clock) on.  With
 * display_lowpower it follows the panel: low-power mode with only the
 * double tap armed (or scanning stopped when double tap to wake is off)
 * before the panel turns off, as Android does, and back to normal once it
 * is on.  Default off, under test.
 */
static bool display_lowpower;
module_param(display_lowpower, bool, 0644);
MODULE_PARM_DESC(display_lowpower,
		 "Low-power mode while the display is off (default: off, under test)");

static void fts_end_contacts(struct fts_ts *ts)
{
	int i;

	for (i = 0; i < FTS_MAX_FINGERS; i++) {
		input_mt_slot(ts->input, i);
		input_mt_report_slot_inactive(ts->input);
	}
	input_mt_sync_frame(ts->input);
	input_sync(ts->input);
}

static int fts_panel_disabling(struct drm_panel_follower *follower)
{
	struct fts_ts *ts = container_of(follower, struct fts_ts, follower);

	if (!READ_ONCE(display_lowpower))
		return 0;
	flush_work(&ts->resume_work);
	if (ts->powered_off || ts->lowpower || ts->scan_off)
		return 0;
	fts_end_contacts(ts);
	if (READ_ONCE(double_tap_wake)) {
		if (fts_enter_lowpower(ts))
			return 0;
		/* Awake: the I2C controller is there, the IRQ need not wait. */
		complete_all(&ts->resumed);
	} else {
		if (fts_set_scan(ts, false))
			return 0;
		ts->scan_off = true;
	}
	ts->panel_off = true;
	return 0;
}

static int fts_panel_enabled(struct drm_panel_follower *follower)
{
	struct fts_ts *ts = container_of(follower, struct fts_ts, follower);

	if (!ts->panel_off)
		return 0;
	ts->panel_off = false;
	if (ts->lowpower)
		fts_leave_lowpower(ts);
	if (ts->scan_off) {
		ts->scan_off = false;
		fts_write_functions(ts);
		if (fts_set_scan(ts, true))
			dev_warn(&ts->client->dev, "cannot restart scanning\n");
	}
	return 0;
}

static const struct drm_panel_follower_funcs fts_panel_follower_funcs = {
	.panel_disabling = fts_panel_disabling,
	.panel_enabled = fts_panel_enabled,
};

static int fts_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct fts_ts *ts;
	int i, ret;

	ts = devm_kzalloc(dev, sizeof(*ts), GFP_KERNEL);
	if (!ts)
		return -ENOMEM;
	ts->client = client;
	mutex_init(&ts->fod_lock);
	INIT_WORK(&ts->resume_work, fts_resume_work);
	INIT_WORK(&ts->function_work, fts_function_work);
	init_completion(&ts->resumed);
	complete_all(&ts->resumed);
	i2c_set_clientdata(client, ts);

	for (i = 0; i < ARRAY_SIZE(fts_supplies); i++)
		ts->supplies[i].supply = fts_supplies[i];
	ret = devm_regulator_bulk_get(dev, ARRAY_SIZE(ts->supplies), ts->supplies);
	if (ret)
		return ret;

	ret = fts_power_on(ts);
	if (ret)
		return ret;
	ret = devm_add_action_or_reset(dev, fts_power_off, ts);
	if (ret)
		return ret;

	ts->input = devm_input_allocate_device(dev);
	if (!ts->input)
		return -ENOMEM;
	ts->input->name = "STM FTS1BA90A Touchscreen";
	ts->input->id.bustype = BUS_I2C;

	input_set_capability(ts->input, EV_ABS, ABS_MT_POSITION_X);
	input_set_capability(ts->input, EV_ABS, ABS_MT_POSITION_Y);
	touchscreen_parse_properties(ts->input, true, &ts->prop);
	input_set_abs_params(ts->input, ABS_MT_TOUCH_MAJOR, 0, 255, 0, 0);
	input_set_abs_params(ts->input, ABS_MT_TOUCH_MINOR, 0, 255, 0, 0);
	input_set_abs_params(ts->input, ABS_MT_PRESSURE, 0, 63, 0, 0);
	input_set_abs_params(ts->input, ABS_MT_TOOL_TYPE, 0, MT_TOOL_PALM, 0, 0);
	ret = input_mt_init_slots(ts->input, FTS_MAX_FINGERS, INPUT_MT_DIRECT);
	if (ret)
		return ret;

	ret = fts_start(ts);
	if (ret)
		return dev_err_probe(dev, ret, "controller did not come up\n");

	/* A separate device for the wake gesture: the touchscreen stays one. */
	ts->gestures = devm_input_allocate_device(dev);
	if (!ts->gestures)
		return -ENOMEM;
	ts->gestures->name = "STM FTS1BA90A Gestures";
	ts->gestures->id.bustype = BUS_I2C;
	input_set_capability(ts->gestures, EV_KEY, KEY_WAKEUP);
	ret = input_register_device(ts->gestures);
	if (ret)
		return ret;
	device_init_wakeup(dev, true);

	ret = devm_request_threaded_irq(dev, client->irq, NULL, fts_irq,
					IRQF_ONESHOT, "fts1ba90a", ts);
	if (ret)
		return ret;

	if (drm_is_panel_follower(dev)) {
		ts->follower.funcs = &fts_panel_follower_funcs;
		ret = devm_drm_panel_add_follower(dev, &ts->follower);
		if (ret)
			return dev_err_probe(dev, ret, "cannot follow the panel\n");
	}

	ret = input_register_device(ts->input);
	if (!ret)
		WRITE_ONCE(fts_instance, ts);
	return ret;
}

static const struct of_device_id fts_of_match[] = {
	{ .compatible = "st,fts1ba90a" },
	{ }
};
MODULE_DEVICE_TABLE(of, fts_of_match);

static struct i2c_driver fts_driver = {
	.driver = {
		.name = "stm-fts1ba90a",
		.of_match_table = fts_of_match,
		.dev_groups = fts_groups,
		.pm = pm_sleep_ptr(&fts_pm_ops),
	},
	.probe = fts_probe,
};
module_i2c_driver(fts_driver);

MODULE_DESCRIPTION("STMicroelectronics FTS1BA90A touchscreen (Samsung protocol)");
MODULE_LICENSE("GPL");
