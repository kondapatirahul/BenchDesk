"""Track open issues by report age."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='issue_open_age',
    title='Open fault aging',
    description='Track open issues by report age.',
    source='issues',
    roles=(
        'member',
        'staff',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Report age',
    group=lambda row,ctx: age_band(row.get('created'),ctx['as_of']),
    date_field='created',
    include=lambda row,ctx: row.get('status')!='Closed',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'unclaimed',
            'Unclaimed records',
            'count',
            lambda row,ctx: row.get('status') == 'Unclaimed',
        ),
        measure(
            'assigned',
            'Assigned records',
            'count',
            lambda row,ctx: row.get('status') == 'Assigned',
        ),
        measure(
            'aged',
            'Open 7+ days',
            'count',
            lambda row,ctx: row.get('status')!='Closed' and (days(row.get('created'),ctx['as_of']) or 0)>=7,
        ),
    ),
))
