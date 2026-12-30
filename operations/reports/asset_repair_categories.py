"""Identify assets under repair for inventory triage."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='asset_repair_categories',
    title='Unavailable equipment by category',
    description='Identify assets under repair for inventory triage.',
    source='assets',
    roles=(
        'staff',
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='',
    include=lambda row,ctx: row.get('status')=='Under repair',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'repair',
            'Under repair records',
            'count',
            lambda row,ctx: row.get('status') == 'Under repair',
        ),
        measure(
            'loaned',
            'On loan records',
            'count',
            lambda row,ctx: row.get('status') == 'On loan',
        ),
    ),
))
