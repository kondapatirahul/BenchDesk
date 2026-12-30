"""Review requested and approved start dates."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='reservation_calendar',
    title='Reservation start calendar',
    description='Review requested and approved start dates.',
    source='reservations',
    roles=(
        'member',
        'staff',
    ),
    dimension='Reservation start month',
    group=lambda row,ctx: month(row.get('starts')),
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
            'days_planned',
            'Mean reserved days',
            'mean',
            lambda row,ctx: (duration(row.get('starts'),row.get('ends'))+1) if duration(row.get('starts'),row.get('ends')) is not None else None,
        ),
    ),
))
