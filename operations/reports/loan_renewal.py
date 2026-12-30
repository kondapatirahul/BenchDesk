"""Review loans with recorded extensions."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_renewal',
    title='Renewal distribution',
    description='Review loans with recorded extensions.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Renewal status',
    group=lambda row,ctx: 'Renewed' if row.get('renewed') else 'Not renewed',
    date_field='issued',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'renewed',
            'Renewed loans',
            'count',
            lambda row,ctx: row.get('renewed')==1,
        ),
        measure(
            'overdue',
            'Open overdue',
            'count',
            lambda row,ctx: row.get('status')=='Open' and schedule_band(row.get('due'),ctx['as_of'])=='Past date',
        ),
        measure(
            'returned',
            'Returned records',
            'count',
            lambda row,ctx: row.get('status') == 'Returned',
        ),
    ),
))
