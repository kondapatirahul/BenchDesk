"""Compare reservation requests by creation."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='reservation_intake',
    title='Reservation creation cohorts',
    description='Compare reservation requests by creation.',
    source='reservations',
    roles=(
        'member',
        'staff',
    ),
    dimension='Creation month',
    group=lambda row,ctx: month(row.get('created')),
    date_field='created',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'requested',
            'Requested records',
            'count',
            lambda row,ctx: row.get('status') == 'Requested',
        ),
        measure(
            'approved',
            'Approved records',
            'count',
            lambda row,ctx: row.get('status') == 'Approved',
        ),
        measure(
            'fulfilled',
            'Fulfilled records',
            'count',
            lambda row,ctx: row.get('status') == 'Fulfilled',
        ),
        measure(
            'fulfillment',
            'Fulfilled (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Fulfilled',
        ),
    ),
))
