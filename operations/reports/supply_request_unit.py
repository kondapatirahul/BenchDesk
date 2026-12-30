"""Compare requested and issued quantities within the same unit type."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='supply_request_unit',
    title='Supply requests by unit',
    description='Compare requested and issued quantities within the same unit type.',
    source='supply_requests',
    roles=(
        'member',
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
            'quantity',
            'Units requested (within unit type)',
            'sum',
            lambda row,ctx: row.get('quantity'),
        ),
        measure(
            'issued_qty',
            'Units issued (within unit type)',
            'sum',
            lambda row,ctx: row.get('quantity') if row.get('status')=='Issued' else 0,
        ),
    ),
))
