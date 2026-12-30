"""Compare actual completed loan returns."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_returns',
    title='Completed returns by month',
    description='Compare actual completed loan returns.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Return month',
    group=lambda row,ctx: month(row.get('returned')),
    date_field='returned',
    include=lambda row,ctx: row.get('status')=='Returned',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'returned',
            'Returned records',
            'count',
            lambda row,ctx: row.get('status') == 'Returned',
        ),
        measure(
            'late',
            'Returned after due date',
            'count',
            lambda row,ctx: row.get('status')=='Returned' and (days(row.get('due'),row.get('returned')) or 0)>0,
        ),
        measure(
            'loan_days',
            'Mean completed loan days',
            'mean',
            lambda row,ctx: duration(row.get('issued'),row.get('returned')),
        ),
    ),
))
