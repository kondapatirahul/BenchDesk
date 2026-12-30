"""Compare room distribution of reservations."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='reservation_room',
    title='Reserved equipment rooms',
    description='Compare room distribution of reservations.',
    source='reservations',
    roles=(
        'member',
        'staff',
    ),
    dimension='Room',
    group=lambda row,ctx: label(row.get('room')),
    date_field='starts',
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
    ),
))
