"""Identify long-open findings."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='finding_age',
    title='Open audit findings aging',
    description='Identify long-open findings.',
    source='findings',
    roles=(
        'audit',
        'admin',
    ),
    dimension='Report age',
    group=lambda row,ctx: age_band(row.get('created'),ctx['as_of']),
    date_field='created',
    include=lambda row,ctx: row.get('status')=='Open',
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
            'aged',
            'Open 7+ days',
            'count',
            lambda row,ctx: row.get('status')=='Open' and (days(row.get('created'),ctx['as_of']) or 0)>=7,
        ),
    ),
))
