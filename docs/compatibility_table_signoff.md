# Red-Cell Compatibility Table (Single Source of Truth)

Configuration item governed by PMP 5.6 and PMP 14.1.  
Source file in code: `backend/apps/core/compatibility.py`  
Expected counts: **27 compatible**, **37 incompatible** (64 donor × patient pairs total).

Rows = **Donor** group. Columns = **Patient** group. `✓` = compatible, `–` = incompatible.

| Donor \ Patient | O- | O+ | A- | A+ | B- | B+ | AB- | AB+ | Compatible Recipients |
|---|---|---|---|---|---|---|---|---|---|
| **O-** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | 8 |
| **O+** | – | ✓ | – | ✓ | – | ✓ | – | ✓ | 4 |
| **A-** | – | – | ✓ | ✓ | – | – | ✓ | ✓ | 4 |
| **A+** | – | – | – | ✓ | – | – | – | ✓ | 2 |
| **B-** | – | – | – | – | ✓ | ✓ | ✓ | ✓ | 4 |
| **B+** | – | – | – | – | – | ✓ | – | ✓ | 2 |
| **AB-** | – | – | – | – | – | – | ✓ | ✓ | 2 |
| **AB+** | – | – | – | – | – | – | – | ✓ | 1 |

## Allocation Substitution Order (PMP 4.3)
For a request of group `X`:
1. Available units of exact group `X`, earliest `expires_at` first.
2. Compatible substitute donor groups ordered by fewest compatible recipient groups first (to conserve `O-` and `O+`), ties broken by earliest `expires_at`.
3. Units with `expires_at <= now + 24 hours` are excluded everywhere.

## Change Control
Changing any cell requires:
1. A sponsor-approved change request (PMP 4.6).
2. Two approving reviewers on the pull request (PMP 14.2).
3. Passing exhaustive 64-pair test `T-01` against an independent antigen-based oracle.

## Sponsor Sign-Off
| Role | Name | Signature | Date |
|---|---|---|---|
| Sponsor (Director of the Blood Bank) | *(Pending Week 3 sign-off)* | | |
| Data & Architecture Lead | Ibraheem Jarrah | | |
| Business Analyst | Abdallah Al-Titi | | |
