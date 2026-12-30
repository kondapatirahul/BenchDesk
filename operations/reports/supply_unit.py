"""Compare quantities within each unit type. Unlike totals, row quantities share a unit."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='supply_unit',
    title='Supply stock by unit type',
    description='Compare quantities within each unit type. Unlike totals, row quantities share a unit.',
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
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'available',
            'Available units (within unit type)',
            'sum',
            lambda row,ctx: row.get('available'),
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
