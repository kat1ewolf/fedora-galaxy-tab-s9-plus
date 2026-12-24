#!/usr/bin/env python3
"""Compile the real Android-style ambient code of a patched gsd-power-manager.c
(gsd-power-ambient-android-style.patch) with fake I/O and drive it through
light scenarios on a fake clock: a passing shadow, sensor noise, lights off,
lights on, a sensor service restart.

    python3 scripts/test-ambient-android-style.py path/to/gsd-power-manager.c

Needs a C compiler and glib2-devel.
"""
import pathlib
import subprocess
import sys
import tempfile

source = pathlib.Path(sys.argv[1]).read_text()


def cut(start, end):
    a = source.index(start)
    return source[a:source.index(end, a)]


constants = cut("#define GSD_AMBIENT_SAMPLE_MS", "\n};\n") + "\n};\n"
code = cut("static gdouble\nambient_curve_target (", "\nstatic void\niio_proxy_changed_cb")

fixture = r'''
#include <glib.h>
#include <math.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
''' + constants + r'''
typedef struct {
 void *settings, *iio_proxy;
 gboolean light_claimed;
 guint ambient_sample_id, ambient_ramp_id;
 gint64 ambient_sample_time[GSD_AMBIENT_MAX_SAMPLES];
 gdouble ambient_sample_lux[GSD_AMBIENT_MAX_SAMPLES];
 guint ambient_n_samples;
 gdouble ambient_lux;
 gint ambient_pending;
 gint64 ambient_pending_since;
 gdouble ambient_goal, ambient_shown;
} GsdPowerManager;

static gint64 clock_us = 1000000;
static double lux = 100;
static double sent = -2; static int n_sent = 0;
static GSourceFunc timer_fn[3]; static guint timer_ms[3]; static void *timer_data[3];

static gint64 fake_time (void) { return clock_us; }
static gboolean fake_enabled (void *p, const char *k) { return TRUE; }
static GVariant *fake_property (void *p, const char *k) {
 return g_variant_ref_sink (strcmp (k, "HasAmbientLight") == 0 ? g_variant_new_boolean (TRUE) : g_variant_new_double (lux));
}
static gboolean shell_brightness_has_control (GsdPowerManager *m) { return TRUE; }
static void shell_brightness_set_auto_target (GsdPowerManager *m, double t) { sent = t; n_sent++; }
static guint fake_timeout_add (guint ms, GSourceFunc fn, gpointer data) {
 for (guint i = 1; i < 3; i++) if (!timer_fn[i]) { timer_fn[i] = fn; timer_ms[i] = ms; timer_data[i] = data; return i; }
 assert (!"too many timers");
}
static gboolean fake_source_remove (guint id) { assert (id > 0 && id < 3 && timer_fn[id]); timer_fn[id] = NULL; return TRUE; }
#define g_get_monotonic_time fake_time
#define g_settings_get_boolean(s, k) fake_enabled (s, k)
#define g_dbus_proxy_get_cached_property fake_property
#define g_timeout_add fake_timeout_add
#define g_source_remove fake_source_remove
'''

main = r'''
/* advance the fake clock in 50 ms steps, firing due timers */
static gint64 due[3];
static void run (double seconds) {
 gint64 end = clock_us + (gint64) (seconds * G_USEC_PER_SEC);
 while (clock_us < end) {
  clock_us += 50000;
  for (guint i = 1; i < 3; i++) {
   if (!timer_fn[i]) { due[i] = 0; continue; }
   if (!due[i]) due[i] = clock_us - 50000 + timer_ms[i] * 1000;
   if (clock_us >= due[i]) {
    due[i] += timer_ms[i] * 1000;
    if (!timer_fn[i] (timer_data[i])) { timer_fn[i] = NULL; due[i] = 0; }
   }
  }
 }
}
#define NEAR(a, b) (fabs ((a) - (b)) < 1e-6)

int main (void) {
 GsdPowerManager m = { .iio_proxy = (void *) 1, .light_claimed = TRUE };
 ambient_reset (&m);

 /* curve */
 assert (NEAR (ambient_curve_target (0), 0.10));
 assert (NEAR (ambient_curve_target (100), 0.45));
 assert (NEAR (ambient_curve_target (10000), 1.0));
 assert (NEAR (ambient_curve_target (50000), 1.0));
 assert (ambient_curve_target (50) > 0.30 && ambient_curve_target (50) < 0.45);

 /* first reading after a claim: target sent at once */
 lux = 100; iio_proxy_changed (&m);
 assert (m.ambient_sample_id && NEAR (sent, 0.45) && n_sent == 1);
 run (20);
 assert (n_sent == 1);

 /* noise of +-8 % and a 3 s shadow do nothing */
 for (int i = 0; i < 80; i++) { lux = 100 + ((i * 37) % 17 - 8); run (0.25); }
 lux = 30; run (3); lux = 100; run (15);
 assert (n_sent == 1 && NEAR (m.ambient_lux, 100));

 /* lights off: dims 4-8 s later (short window + 4 s debounce), and the
  * ramp to 10 % takes (0.45 - 0.10) / 0.20 = 1.75 s */
 double t = 0, t_goal = -1, t_done = -1;
 lux = 0;
 while (t < 15) {
  run (0.05); t += 0.05;
  if (t_goal < 0 && NEAR (m.ambient_goal, 0.10)) t_goal = t;
  if (t_done < 0 && NEAR (sent, 0.10)) t_done = t;
 }
 printf ("lights off: target after %.2f s, ramp %.2f s\n", t_goal, t_done - t_goal);
 assert (t_goal >= 4 && t_goal <= 8);
 assert (t_done - t_goal >= 1.5 && t_done - t_goal <= 2.1);
 assert (!m.ambient_ramp_id);

 /* a dark room does not darken further: 0 lux, no event */
 int before = n_sent; run (20); assert (n_sent == before);

 /* a lit reading of 2 lux stays in the dead band (3 lux minimum) */
 lux = 2; run (10); assert (n_sent == before && NEAR (m.ambient_lux, 0));

 /* lights on: brightens 4-6 s later; the ramp to the 300 lux target
  * takes (0.58 - 0.10) / 0.25 = 1.9 s */
 t = 0; t_goal = -1; t_done = -1;
 lux = 300;
 while (t < 15) {
  run (0.05); t += 0.05;
  if (t_goal < 0 && m.ambient_goal > 0.5) t_goal = t;
  if (t_done < 0 && NEAR (sent, ambient_curve_target (300))) t_done = t;
 }
 printf ("lights on: target after %.2f s, ramp %.2f s\n", t_goal, t_done - t_goal);
 assert (t_goal >= 4 && t_goal <= 6);
 assert (t_done - t_goal >= 1.6 && t_done - t_goal <= 2.2);

 /* the sensor service restarts: state cleared, first reading sent at once */
 ambient_reset (&m); assert (!m.ambient_sample_id && !m.ambient_ramp_id);
 lux = 1000; n_sent = 0; iio_proxy_changed (&m);
 assert (n_sent == 1 && NEAR (sent, 0.75));

 /* released: the sampling timer stops itself */
 m.light_claimed = FALSE; run (1); assert (m.ambient_sample_id == 0);

 g_print ("PASS: curve, first reading, noise and a 3 s shadow ignored, lights off/on with debounce and ramp, dark room stable, restart\n");
 return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp)
    (path / "test.c").write_text(fixture + code + main)
    flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "glib-2.0"], text=True).split()
    subprocess.run(["cc", "-Wall", "-Werror", "-Wno-unused-function", str(path / "test.c"),
                    "-o", str(path / "test"), *flags, "-lm"], check=True)
    subprocess.run([str(path / "test")], check=True)
