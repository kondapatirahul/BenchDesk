"""Locate requests awaiting review."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='procurement_pending',
    title='Pending purchases by category',
    description='Locate requests awaiting review.',
    source='procurement',
    roles=(
        'stock',
        'admin',
        'audit',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='created',
    include=lambda row,ctx: row.get('status')=='Pending',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'pending',
            'Pending records',
            'count',
            lambda row,ctx: row.get('status') == 'Pending',
        ),
        measure(
            'aged',
            'Pending 7+ days',
            'count',
            lambda row,ctx: row.get('status')=='Pending' and (days(row.get('created'),ctx['as_of']) or 0)>=7,
        ),
    ),
))
