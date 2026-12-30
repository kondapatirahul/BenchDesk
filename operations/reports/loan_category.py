"""Compare borrowing activity by category."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_category',
    title='Demand by equipment category',
    description='Compare borrowing activity by category.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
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
            'open',
            'Open records',
            'count',
            lambda row,ctx: row.get('status') == 'Open',
        ),
        measure(
            'returned',
            'Returned records',
            'count',
            lambda row,ctx: row.get('status') == 'Returned',
        ),
        measure(
            'overdue',
            'Open overdue',
            'count',
            lambda row,ctx: row.get('status')=='Open' and schedule_band(row.get('due'),ctx['as_of'])=='Past date',
        ),
        measure(
            'kit',
            'Kit-linked loans',
            'count',
            lambda row,ctx: row.get('kit')==1,
        ),
    ),
))
