"""Compare days from issue creation to closure."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='issue_closed',
    title='Completed fault resolution',
    description='Compare days from issue creation to closure.',
    source='issues',
    roles=(
        'member',
        'staff',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='closed',
    include=lambda row,ctx: row.get('status')=='Closed',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'closed',
            'Closed records',
            'count',
            lambda row,ctx: row.get('status') == 'Closed',
        ),
        measure(
            'resolution_days',
            'Mean days to closure',
            'mean',
            lambda row,ctx: duration(row.get('created'),row.get('closed')),
        ),
    ),
))
