# Fingerprint model data

`egoptbds.dat`: the EL721 optical sensor's BDS blob from an SM-X810 (Galaxy
Tab S9+) running One UI (`/data/vendor/biometrics/meta/`), sha256
`1fd40e9808e572e1fa9f4d1ced0aa630cc18d9aa29a9c98bcbc079cfb718f108` (see `SHA256SUMS`).  It is model data, not a unit's
calibration: an SM-X910's copy works on an SM-X810.  Some units have no copy
in `sec_efs` (One UI keeps it only under encrypted `/data`), so
`gts9p-fingerprint` installs this one as the fallback that
`ubuntu-gts9u-fingerprint-provision` uses after EFS and an owner import.
