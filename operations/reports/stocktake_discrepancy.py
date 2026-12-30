"""Review sessions with recorded differences."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='stocktake_discrepancy',
    title='Count discrepancy evidence',
    description='Review sessions with recorded differences.',
    source='stocktakes',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Count evidence',
    group=lambda row,ctx: 'Discrepancy recorded' if row.get('discrepancies',0)>0 else 'No discrepancy recorded',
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
    ),
))
