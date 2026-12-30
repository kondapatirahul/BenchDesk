"""Identify supply SKUs at or below reorder point."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='supply_low',
    title='Low stock by unit type',
    description='Identify supply SKUs at or below reorder point.',
    source='supplies',
    roles=(
        'staff',
        'stock',
        'audit',
        'admin',
    ),
    dimension='Unit',
    group=lambda row,ctx: label(row.get('unit')),
    date_field='created',
    include=lambda row,ctx: row.get('status')=='Low stock',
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
            'shortfall',
            'Units below reorder point',
            'sum',
            lambda row,ctx: max(0,row.get('reorder_at',0)-row.get('available',0)),
        ),
        measure(
            'out',
            'Out of stock',
            'count',
            lambda row,ctx: row.get('available')==0,
        ),
    ),
))
