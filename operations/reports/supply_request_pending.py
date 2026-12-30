"""Review quantities requested but not issued."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='supply_request_pending',
    title='Pending consumables by unit',
    description='Review quantities requested but not issued.',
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
    include=lambda row,ctx: row.get('status')=='Requested',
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
            'requested',
            'Requested records',
            'count',
            lambda row,ctx: row.get('status') == 'Requested',
        ),
    ),
))
