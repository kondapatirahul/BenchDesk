"""Identify completed training records approaching expiry."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='training_expiry',
    title='Induction expiry window',
    description='Identify completed training records approaching expiry.',
    source='training',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Expiry window',
    group=lambda row,ctx: schedule_band(row.get('expires'),ctx['as_of']),
    date_field='expires',
    include=lambda row,ctx: row.get('status')=='Completed',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'completed',
            'Completed records',
            'count',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
        measure(
            'expired',
            'Completed but expired',
            'count',
            lambda row,ctx: row.get('status')=='Completed' and schedule_band(row.get('expires'),ctx['as_of'])=='Past date',
        ),
        measure(
            'expiring',
            'Completed expiring in 7 days',
            'count',
            lambda row,ctx: row.get('status')=='Completed' and schedule_band(row.get('expires'),ctx['as_of']) in ('Today','Next 7 days'),
        ),
    ),
))
