# Fingerprint model data

`egoptbds.dat`: the EL721 optical sensor's BDS blob, as One UI keeps it in
`/data/vendor/biometrics/meta/`. It is the fingerprint TA's own *empty* blob:
on 2026-12-24 the TA's read-back (control 82) after a fresh start returned
exactly this file, and the owner's One UI copy is identical. sha256
`1fd40e9808e572e1fa9f4d1ced0aa630cc18d9aa29a9c98bcbc079cfb718f108` (see `SHA256SUMS`). Nothing about it is
per-unit, so there is nothing to import from Android. Units have no copy in
`sec_efs` (One UI keeps it only under encrypted `/data`), so
`gts9p-fingerprint` installs this one and `ubuntu-gts9u-fingerprint-provision`
uses it when EFS has none. libfprint sends it the way the published driver
always has; see `el721_qtee_load_bds()` for why that sequence stays.
