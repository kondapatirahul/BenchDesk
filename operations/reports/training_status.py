"""Track documented induction records."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='training_status',
    title='Safety induction status',
    description='Track documented induction records.',
    source='training',
    roles=(
        'member',
        'staff',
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
            'expired',
            'Completed but expired',
            'count',
            lambda row,ctx: row.get('status')=='Completed' and schedule_band(row.get('expires'),ctx['as_of'])=='Past date',
        ),
    ),
))
