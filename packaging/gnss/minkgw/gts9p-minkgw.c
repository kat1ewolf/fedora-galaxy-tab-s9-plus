// SPDX-License-Identifier: BSD-3-Clause-Clear
/*
 * gts9p-minkgw: the host side of the modem's MINK link to QTEE, for the
 * Galaxy Tab S9+ GNSS bring-up (docs/gps.md).
 *
 * The modem's location task opens CTunnelInvokeMgr (UID 124) in QTEE through
 * QRTR service 5013 (version 1, instance 1): on One UI Qualcomm's ssgtzd
 * serves it.  This does the same as minkipc's MinkModemOpener: an
 * IMinkModemOpener endpoint on a MinkSocket QRTR server, whose open() asks
 * QTEE's client environment (libminkadaptor over the kernel's qcomtee
 * driver) for the object.  MinkSocket and libminkadaptor carry every later
 * call between the modem and QTEE.
 */
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include "object.h"
#include "MinkCom.h"
#include "IClientEnv.h"
#include "IMinkModemOpener.h"
#include "IMinkModemOpener_invoke.h"
#include "libqrtr.h"
#include "minkipc.h"

#define MODEM_SERVICE 5013
#define MODEM_SERVICE_VERSION 1
#define MODEM_SERVICE_INSTANCE 1
#define CTunnelInvokeMgr_UID 124

#define log(...) do { fprintf(stderr, "gts9p-minkgw: " __VA_ARGS__); fputc('\n', stderr); } while (0)

typedef struct {
	int refs;
	Object clientEnv;
	Object modemObj;	/* the modem hub's object (one client) */
	pthread_mutex_t lock;
} Opener;

static int32_t Opener_retain(Opener *me)
{
	__atomic_add_fetch(&me->refs, 1, __ATOMIC_SEQ_CST);
	return Object_OK;
}

static int32_t Opener_release(Opener *me)
{
	/* The opener lives as long as the daemon. */
	__atomic_sub_fetch(&me->refs, 1, __ATOMIC_SEQ_CST);
	return Object_OK;
}

static int32_t Opener_open(Opener *me, uint32_t uid, Object *obj)
{
	int32_t ret;

	if (uid != CTunnelInvokeMgr_UID) {
		log("open(%u): not served", uid);
		return Object_ERROR;
	}
	ret = IClientEnv_open(me->clientEnv, uid, obj);
	log("open(%u) in QTEE: %d", uid, ret);
	return ret;
}

static int32_t Opener_register(Opener *me, Object in, int32_t *handle)
{
	if (Object_isNull(in))
		return Object_ERROR;
	pthread_mutex_lock(&me->lock);
	/* One modem hub at a time; a restarted modem replaces the old one. */
	Object_ASSIGN(me->modemObj, in);
	pthread_mutex_unlock(&me->lock);
	*handle = 0;
	log("register: modem object kept as handle 0");
	return Object_OK;
}

static int32_t Opener_unregister(Opener *me, int32_t handle)
{
	if (handle != 0)
		return Object_ERROR;
	pthread_mutex_lock(&me->lock);
	Object_ASSIGN_NULL(me->modemObj);
	pthread_mutex_unlock(&me->lock);
	log("unregister: handle 0");
	return Object_OK;
}

IMinkModemOpener_DEFINE_INVOKE(Opener_invoke, Opener_, Opener *)

int main(void)
{
	static Opener opener = { .refs = 1, .lock = PTHREAD_MUTEX_INITIALIZER };
	Object root = Object_NULL;
	Object endpoint;
	struct timeval tv = { 0 };
	MinkIPC *service;
	int ret, fd;

	ret = MinkCom_getRootEnvObject(&root);
	if (ret) {
		log("no QTEE root object (%d): is /dev/tee0 there?", ret);
		return 1;
	}
	ret = MinkCom_getClientEnvObject(root, &opener.clientEnv);
	if (ret) {
		log("no QTEE client environment (%d)", ret);
		return 1;
	}
	endpoint = (Object){ Opener_invoke, &opener };

	fd = qrtr_open(0);
	if (fd < 0) {
		log("qrtr_open: %s", strerror(-fd));
		return 1;
	}
	/* MinkSocket wants a blocking socket */
	setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
	ret = qrtr_publish(fd, MODEM_SERVICE, MODEM_SERVICE_VERSION, MODEM_SERVICE_INSTANCE);
	if (ret) {
		log("qrtr_publish: %d", ret);
		return 1;
	}
	service = MinkIPC_startServiceOnSocket_QRTR(fd, endpoint);
	if (!service) {
		log("cannot start the MinkSocket service");
		return 1;
	}
	log("serving QRTR %d (v%d, instance %d)", MODEM_SERVICE,
	    MODEM_SERVICE_VERSION, MODEM_SERVICE_INSTANCE);
	MinkIPC_join(service);
	MinkIPC_release(service);
	return 0;
}
