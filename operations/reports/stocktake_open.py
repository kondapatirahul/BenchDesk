"""Review counting or submitted sessions."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='stocktake_open',
    title='Open count workload',
    description='Review counting or submitted sessions.',
    source='stocktakes',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Room',
    group=lambda row,ctx: label(row.get('room')),
    date_field='created',
    include=lambda row,ctx: row.get('status')!='Closed',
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
