"""Compare asset counts and recorded discrepancies."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='stocktake_room',
    title='Room count coverage',
    description='Compare asset counts and recorded discrepancies.',
    source='stocktakes',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Room',
    group=lambda row,ctx: label(row.get('room')),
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
            'items',
            'Expected equipment',
            'sum',
            lambda row,ctx: row.get('items'),
        ),
        measure(
            'remaining',
            'Uncounted equipment',
            'sum',
            lambda row,ctx: row.get('remaining'),
        ),
        measure(
            'discrepancies',
            'Discrepancies',
            'sum',
            lambda row,ctx: row.get('discrepancies'),
        ),
        measure(
            'closed',
            'Closed records',
            'count',
            lambda row,ctx: row.get('status') == 'Closed',
        ),
    ),
))
