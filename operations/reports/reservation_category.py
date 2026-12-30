"""Review planned demand by equipment category."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='reservation_category',
    title='Reservation demand by category',
    description='Review planned demand by equipment category.',
    source='reservations',
    roles=(
        'member',
        'staff',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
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
