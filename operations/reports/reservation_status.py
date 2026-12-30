"""Track booking requests and outcomes."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='reservation_status',
    title='Reservation lifecycle',
    description='Track booking requests and outcomes.',
    source='reservations',
    roles=(
        'member',
        'staff',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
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
        measure(
            'cancelled',
            'Cancelled records',
            'count',
            lambda row,ctx: row.get('status') == 'Cancelled',
        ),
    ),
))
