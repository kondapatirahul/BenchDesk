"""Identify categories of audit findings."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='finding_category',
    title='Findings by category',
    description='Identify categories of audit findings.',
    source='findings',
    roles=(
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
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
            'open',
            'Open records',
            'count',
            lambda row,ctx: row.get('status') == 'Open',
        ),
        measure(
            'resolved',
            'Resolved records',
            'count',
            lambda row,ctx: row.get('status') == 'Resolved',
        ),
        measure(
            'resolved_rate',
            'Resolved (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Resolved',
        ),
    ),
))
