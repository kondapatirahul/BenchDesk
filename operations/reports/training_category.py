"""Review category-specific induction records."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='training_category',
    title='Safety induction category',
    description='Review category-specific induction records.',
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
