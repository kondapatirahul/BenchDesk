"""Compare intake cohorts and current outcomes."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='training_intake',
    title='Induction request cohorts',
    description='Compare intake cohorts and current outcomes.',
    source='training',
    roles=(
        'member',
        'staff',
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
            'requested',
            'Requested records',
            'count',
            lambda row,ctx: row.get('status') == 'Requested',
        ),
        measure(
            'completed',
            'Completed records',
            'count',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
        measure(
            'declined',
            'Declined records',
            'count',
            lambda row,ctx: row.get('status') == 'Declined',
        ),
        measure(
            'completion',
            'Completed (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
    ),
))
