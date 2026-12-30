"""Review induction requests awaiting assessment."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='training_pending',
    title='Pending induction categories',
    description='Review induction requests awaiting assessment.',
    source='training',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='created',
    include=lambda row,ctx: row.get('status')=='Requested',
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
    ),
))
