"""Compare movement quantities within each unit type."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='movement_unit',
    title='Consumable movements by unit',
    description='Compare movement quantities within each unit type.',
    source='movement',
    roles=(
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
            'in_qty',
            'Units received (within unit type)',
            'sum',
            lambda row,ctx: max(0,row.get('delta',0)),
        ),
        measure(
            'out_qty',
            'Units issued (within unit type)',
            'sum',
            lambda row,ctx: max(0,-row.get('delta',0)),
        ),
        measure(
            'net_qty',
            'Net units (within unit type)',
            'sum',
            lambda row,ctx: row.get('delta'),
        ),
    ),
))
