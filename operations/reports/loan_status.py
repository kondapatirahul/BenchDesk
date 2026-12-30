"""Review current loans and returned items."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_status',
    title='Lending lifecycle',
    description='Review current loans and returned items.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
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
            'late',
            'Returned after due date',
            'count',
            lambda row,ctx: row.get('status')=='Returned' and (days(row.get('due'),row.get('returned')) or 0)>0,
        ),
    ),
))
