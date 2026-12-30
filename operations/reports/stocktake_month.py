"""Review count sessions by creation month."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='stocktake_month',
    title='Room count trend',
    description='Review count sessions by creation month.',
    source='stocktakes',
    roles=(
        'stock',
        'audit',
        'admin',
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
            'items',
            'Expected equipment',
            'sum',
            lambda row,ctx: row.get('items'),
        ),
        measure(
            'discrepancies',
            'Discrepancies',
            'sum',
            lambda row,ctx: row.get('discrepancies'),
        ),
        measure(
            'closed_rate',
            'Closed (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Closed',
        ),
    ),
))
