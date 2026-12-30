"""Distinguish positive receipt and negative issue records."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='movement_status',
    title='Supply movement lifecycle',
    description='Distinguish positive receipt and negative issue records.',
    source='movement',
    roles=(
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
