"""Review available issue records by status."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='issue_queue',
    title='Fault report queue',
    description='Review available issue records by status.',
    source='issues',
    roles=(
        'member',
        'staff',
        'tech',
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
            'closed',
            'Closed records',
            'count',
            lambda row,ctx: row.get('status') == 'Closed',
        ),
        measure(
            'aged',
            'Open 7+ days',
            'count',
            lambda row,ctx: row.get('status')!='Closed' and (days(row.get('created'),ctx['as_of']) or 0)>=7,
        ),
    ),
))
