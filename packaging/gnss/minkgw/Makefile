# SPDX-License-Identifier: MIT
# gts9p-minkgw from Qualcomm's minkipc (MinkSocket, libminkadaptor) and
# quic-teec (libqcomtee), compiled straight in: no CMake, no idlc (the
# generated headers are in generated/).
#   make MINKIPC=<minkipc tree> TEEC=<quic-teec tree>
MINKIPC ?= minkipc
TEEC ?= quic-teec
CC ?= gcc
CFLAGS ?= -O2 -g
M := $(MINKIPC)/libmink/Transport/MinkSocket
A := $(MINKIPC)/libminkadaptor
T := $(TEEC)/libqcomtee

SRCS := $(addprefix $(M)/sock/, minkipc.c minksocket.c msforwarder.c Marshalling.c \
	ObjectTable.c ThreadPool.c Primordial.c SockAgnostic.c Utils.c Profiling.c \
	LinkCredentials.c CredentialsAdapter.c xtzdCredentials.c SockQRTR.c SockUNIX.c) \
	$(addprefix $(M)/sharemm/src/, CConfinement.c WrappedMemparcel.c ShareMemory.c \
	RemoteShareMemory.c stub.c MinkMem.c MSMem.c) \
	$(M)/vmosal/VmOsalUnix.c $(M)/ext/itoa.c $(M)/ext/strlcpy.c \
	$(MINKIPC)/libmink/Transport/FdWrapper/src/fdwrapper.c
ADAPTOR := $(A)/src/supplicant.c $(A)/src/mink_adaptor.c $(A)/src/syscall.S
QCOMTEE := $(T)/src/qcomtee_object.c $(T)/src/objects/credentials_obj.c $(T)/src/objects/mem_obj.c

DEFS := -DOFFTARGET -DSTUB -DVNDR_SMCINVOKE_QRTR -DVNDR_UNIXSOCK -DSMCINVOKE_QRTR -DREMOTE_SHAREMM
INCS := -Igenerated -I$(M)/kernel -I$(M)/include -I$(M)/sock -I$(M)/sharemm/inc \
	-I$(MINKIPC)/libmink/SDK/QTVM/inc -I$(A)/include \
	-I$(MINKIPC)/libmink/Transport/FdWrapper/interface \
	-I$(MINKIPC)/libmink/SDK/QTVM/libs/libvmmem/include

all: gts9p-minkgw

libqcomtee.a: $(QCOMTEE)
	rm -rf obj-qcomtee && mkdir obj-qcomtee
	cd obj-qcomtee && $(CC) $(CFLAGS) -c -I$(abspath $(T))/include -I$(abspath $(T))/src $(abspath $(QCOMTEE))
	$(AR) rcs $@ obj-qcomtee/*.o

libminkadaptor.a: $(ADAPTOR) libqcomtee.a
	rm -rf obj-adaptor && mkdir obj-adaptor
	cd obj-adaptor && $(CC) $(CFLAGS) -c -I$(abspath $(A))/include -I$(abspath $(A))/src \
		-I$(abspath $(T))/include $(abspath $(ADAPTOR))
	$(AR) rcs $@ obj-adaptor/*.o

libminksocket.a: $(SRCS)
	rm -rf obj-sock && mkdir obj-sock
	cd obj-sock && $(CC) $(CFLAGS) -Wno-unused-parameter -c -include $(abspath mink_compat.h) \
		$(DEFS) $(patsubst -I%,-I$(CURDIR)/%,$(filter -Igenerated,$(INCS))) \
		$(foreach i,$(filter-out -Igenerated,$(INCS)),-I$(abspath $(patsubst -I%,%,$(i)))) \
		$(abspath $(SRCS))
	$(AR) rcs $@ obj-sock/*.o

gts9p-minkgw: gts9p-minkgw.c libminksocket.a libminkadaptor.a libqcomtee.a
	$(CC) $(CFLAGS) $(LDFLAGS) -Wall -Wno-unused-parameter -include mink_compat.h $(DEFS) $(INCS) \
		-o $@ gts9p-minkgw.c libminksocket.a libminkadaptor.a libqcomtee.a \
		-lqrtr -lcbor -lpthread

clean:
	rm -rf obj-* *.a gts9p-minkgw
.PHONY: all clean
