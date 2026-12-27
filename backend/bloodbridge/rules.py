"""Single versioned configuration file for BloodBridge safety & policy rules (PMP 14.1).

Changing any value requires a sponsor-approved change request (PMP 4.6)
and updated automated tests.
"""

APP_VERSION = "1.0.0"
RULE_PARAMS_VERSION = "1.0.0"

# Donor eligibility (FR-02)
MIN_DONOR_AGE = 18
MAX_DONOR_AGE = 65
MIN_DONOR_WEIGHT_KG = 50

# Donation & expiry rules (FR-03, FR-09)
DONATION_INTERVAL_DAYS = 56
UNIT_EXPIRY_DAYS = 42

# Reservation rules (FR-06, FR-08)
RESERVATION_HOURS = 24
RESERVATION_EXCLUSION_HOURS = 24

# Reactive screening deferral (FR-04, FR-18)
DEFERRAL_MONTHS = 12

# Dashboard & jobs (FR-10, PMP 5.8)
SOON_EXPIRING_DAYS = 7
JOB_INTERVAL_MINUTES = 5
HEARTBEAT_STALE_MINUTES = 15

# Request limits (FR-05)
MIN_REQUEST_UNITS = 1
MAX_REQUEST_UNITS = 6

# Retention parameter (NFR-05; configurable per hospital policy)
DATA_RETENTION_DAYS = 3650
