"""Review intake by calendar month."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='issue_intake',
    title='Fault intake cohorts',
    description='Review intake by calendar month.',
    source='issues',
    roles=(
        'member',
        'staff',
        'tech',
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
            'closed_rate',
            'Closed (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Closed',
        ),
    ),
))
