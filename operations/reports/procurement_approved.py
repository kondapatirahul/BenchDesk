"""Identify approved requests not yet received."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='procurement_approved',
    title='Approved awaiting receipt',
    description='Identify approved requests not yet received.',
    source='procurement',
    roles=(
        'stock',
        'admin',
        'audit',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='created',
    include=lambda row,ctx: row.get('status')=='Approved',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'approved',
            'Approved records',
            'count',
            lambda row,ctx: row.get('status') == 'Approved',
        ),
    ),
))
