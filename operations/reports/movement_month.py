"""Review movement event counts by month."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='movement_month',
    title='Supply movement activity',
    description='Review movement event counts by month.',
    source='movement',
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
            'receipts',
            'Receipt records',
            'count',
            lambda row,ctx: row.get('status') == 'Receipt',
        ),
        measure(
            'issues',
            'Issue records',
            'count',
            lambda row,ctx: row.get('status') == 'Issue',
        ),
    ),
))
