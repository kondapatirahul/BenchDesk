"""Review count sessions with remaining work."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='stocktake_status',
    title='Room count lifecycle',
    description='Review count sessions with remaining work.',
    source='stocktakes',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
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
            'counting',
            'Counting records',
            'count',
            lambda row,ctx: row.get('status') == 'Counting',
        ),
        measure(
            'submitted',
            'Submitted records',
            'count',
            lambda row,ctx: row.get('status') == 'Submitted',
        ),
        measure(
            'closed',
            'Closed records',
            'count',
            lambda row,ctx: row.get('status') == 'Closed',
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
    ),
))
