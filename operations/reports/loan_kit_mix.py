"""Compare linked kit and individual checkout records."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_kit_mix',
    title='Kit versus individual loans',
    description='Compare linked kit and individual checkout records.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Loan channel',
    group=lambda row,ctx: 'Kit' if row.get('kit') else 'Individual',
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
