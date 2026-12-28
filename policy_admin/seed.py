"""Load synthetic policies and clauses. Safe to run repeatedly.

    python3 -m policy_admin.seed
"""
from datetime import date

from .config import load_settings
from .db import ClauseRow, PolicyRow, make_session_factory

# (clause_id, heading, text) - all invented for the capstone
CLAUSES = [
    ('CLS-PER-001', 'Policy schedule',
     'The schedule states the policyholder, vehicle, cover selected and period of insurance, and forms part of this policy.'),
    ('CLS-PER-002', 'Start of cover',
     'Cover begins on the start date shown in the schedule and not before.'),
    ('CLS-PER-003', 'Renewal',
     'Cover continues after the end date only if the policy is renewed and the renewal premium is paid.'),
    ('CLS-PER-004', 'Cancellation',
     'If the policy is cancelled, no cover applies to loss occurring on or after the cancellation date.'),
    ('CLS-PER-005', 'Non-payment of premium',
     'We may cancel the policy for non-payment of premium after written notice.'),
    ('CLS-PER-006', 'Period of cover',
     'Cover applies only to loss occurring between the start and end dates stated in the schedule, regardless of any status recorded on our systems.'),
    ('CLS-COL-001', 'Collision cover',
     'We pay for accidental damage to the insured vehicle caused by collision with another vehicle or object, including potholes and guardrails.'),
    ('CLS-COL-002', 'Excess',
     'The deductible shown in the schedule is subtracted from every collision payment.'),
    ('CLS-COL-003', 'Repair or cash settlement',
     'We may repair the vehicle, replace damaged parts, or pay the reasonable cost of repair.'),
    ('CLS-COL-004', 'Total loss',
     'The vehicle is a total loss when the cost of repair is close to or above its value immediately before the incident.'),
    ('CLS-COL-005', 'Valuation',
     'The most we pay is the market value of the vehicle or the coverage limit, whichever is lower.'),
    ('CLS-COL-006', 'Towing and storage',
     'Reasonable towing and storage costs following a covered collision are included.'),
    ('CLS-CMP-001', 'Comprehensive cover',
     'We pay for damage to the vehicle caused other than by collision, including fire, theft, vandalism and falling objects.'),
    ('CLS-CMP-002', 'Theft',
     'Theft of the vehicle is covered if it is reported to the police without delay and all keys are accounted for.'),
    ('CLS-CMP-003', 'Glass and windscreen',
     'Damage to the windscreen and windows is covered, including cracks caused by stones.'),
    ('CLS-CMP-004', 'Weather damage',
     'Damage caused by hail, storm or falling trees is covered.'),
    ('CLS-CMP-005', 'Animal strike',
     'Damage caused by striking an animal is covered.'),
    ('CLS-CMP-006', 'Vandalism',
     'Malicious damage is covered when reported to the police.'),
    ('CLS-EXC-001', 'Intentional damage',
     'We do not cover damage caused deliberately by you or with your consent.'),
    ('CLS-EXC-002', 'Racing',
     'We do not cover loss while the vehicle is used for racing, speed testing or on a track.'),
    ('CLS-EXC-003', 'Unlicensed driving',
     'We do not cover loss while the driver holds no valid licence.'),
    ('CLS-EXC-004', 'Alcohol and drugs',
     'We do not cover loss while the driver is over the legal alcohol limit or impaired by drugs.'),
    ('CLS-EXC-005', 'Mechanical breakdown',
     'We do not cover mechanical or electrical failure unless caused by a covered event.'),
    ('CLS-EXC-006', 'Flood',
     'We do not cover damage caused by flood or rising water unless flood cover is shown in the schedule.'),
    ('CLS-EXC-007', 'War and nuclear risks',
     'We do not cover loss arising from war, civil unrest or nuclear contamination.'),
    ('CLS-EXC-014', 'Wear and tear',
     'We do not cover wear and tear, gradual deterioration, corrosion or tyre wear that is not caused by a covered accident.'),
    ('CLS-DRV-001', 'Listed drivers',
     'Cover applies when the vehicle is driven by a driver listed in the schedule.'),
    ('CLS-DRV-002', 'Permitted unlisted drivers',
     'An unlisted licensed driver is covered only for occasional use with your permission, if the schedule allows it.'),
    ('CLS-DRV-003', 'Young drivers',
     'A higher deductible applies to listed drivers under twenty five.'),
    ('CLS-DRV-004', 'Disclosure of drivers',
     'You must tell us about every person who regularly drives the vehicle.'),
    ('CLS-USE-001', 'Private use',
     'Cover applies to social, domestic and commuting use.'),
    ('CLS-USE-002', 'Business use',
     'Business use is covered only if shown in the schedule.'),
    ('CLS-USE-003', 'Delivery and ride hailing',
     'We do not cover loss while the vehicle carries goods or passengers for payment, including courier and ride hailing work, unless endorsed.'),
    ('CLS-USE-004', 'Hire and loan',
     'We do not cover loss while the vehicle is hired out for reward.'),
    ('CLS-FRD-001', 'Fraudulent claims',
     'We may refuse a claim that is fraudulent, exaggerated or supported by false documents.'),
    ('CLS-FRD-002', 'Notification of loss',
     'You must report an incident promptly and give a truthful account of how it happened.'),
    ('CLS-FRD-003', 'Cooperation',
     'You must provide documents, photos, repair estimates and medical information we reasonably request.'),
    ('CLS-FRD-004', 'Injury claims',
     'Injury claims must be supported by medical evidence dated consistently with the incident.'),
]


def _ids(*areas: str) -> list[str]:
    return [clause_id for clause_id, _, _ in CLAUSES if clause_id.split("-")[1] in areas]


def _policy(policy_id, status, start, end, driver, value, coverages, clause_ids):
    return dict(policy_id=policy_id, status_field=status, term_start=start, term_end=end,
                cancelled_on=None, listed_driver_tokens=[driver], vehicle_value_minor=value,
                deductible_minor=50_000, coverage_limit_minor=2_500_000, coverages=coverages,
                clause_ids=clause_ids)


POLICIES = [
    # Status says Active, but the term ended three days before claim CLM-2024-2822.
    _policy("POL-0007731", "Active", date(2023, 1, 28), date(2024, 1, 28), "CLMNT-A91F",
            1_050_000, ["collision", "comprehensive"],
            _ids("PER", "COL", "CMP", "EXC", "DRV", "USE", "FRD")),
    _policy("POL-0004102", "Active", date(2023, 9, 1), date(2024, 8, 31), "CLMNT-B207",
            1_800_000, ["collision", "comprehensive"],
            _ids("PER", "COL", "CMP", "EXC", "DRV", "USE", "FRD")),
    # Comprehensive only: carries no collision clauses.
    _policy("POL-0005519", "Active", date(2024, 1, 1), date(2024, 12, 31), "CLMNT-C550",
            900_000, ["comprehensive"], _ids("PER", "CMP", "EXC", "DRV", "USE", "FRD")),
]


def seed(sessions) -> int:
    added = 0
    with sessions.begin() as session:
        for clause_id, heading, text in CLAUSES:
            if not session.get(ClauseRow, clause_id):
                session.add(ClauseRow(clause_id=clause_id, heading=heading, text=text))
        for policy in POLICIES:
            if not session.get(PolicyRow, policy["policy_id"]):
                session.add(PolicyRow(**policy))
                added += 1
    return added


if __name__ == "__main__":
    from . import demo

    sessions = make_session_factory(load_settings().database_url)
    print(f"Seeded {seed(sessions) + demo.seed(sessions)} new policy(ies).")
