"""Review stock units below reorder points."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='supply_status',
    title='Supply replenishment status',
    description='Review stock units below reorder points.',
    source='supplies',
    roles=(
        'staff',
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
            'low',
            'Low stock records',
            'count',
            lambda row,ctx: row.get('status') == 'Low stock',
        ),
        measure(
            'healthy',
            'Above reorder point records',
            'count',
            lambda row,ctx: row.get('status') == 'Above reorder point',
        ),
        measure(
            'out',
            'Out of stock',
            'count',
            lambda row,ctx: row.get('available')==0,
        ),
    ),
))
