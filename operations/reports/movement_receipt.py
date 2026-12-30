"""Review received quantities within each unit type."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='movement_receipt',
    title='Supply receipt quantities',
    description='Review received quantities within each unit type.',
    source='movement',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Unit',
    group=lambda row,ctx: label(row.get('unit')),
    date_field='created',
    include=lambda row,ctx: row.get('status')=='Receipt',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'receipts',
            'Receipt records',
            'count',
            lambda row,ctx: row.get('status') == 'Receipt',
        ),
        measure(
            'in_qty',
            'Units received (within unit type)',
            'sum',
            lambda row,ctx: max(0,row.get('delta',0)),
        ),
    ),
))
