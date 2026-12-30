"""Compare categories of requested purchases."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='procurement_category',
    title='Procurement category demand',
    description='Compare categories of requested purchases.',
    source='procurement',
    roles=(
        'stock',
        'admin',
        'audit',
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
            'pending',
            'Pending records',
            'count',
            lambda row,ctx: row.get('status') == 'Pending',
        ),
        measure(
            'approved',
            'Approved records',
            'count',
            lambda row,ctx: row.get('status') == 'Approved',
        ),
        measure(
            'received',
            'Received records',
            'count',
            lambda row,ctx: row.get('status') == 'Received',
        ),
        measure(
            'declined',
            'Declined records',
            'count',
            lambda row,ctx: row.get('status') == 'Declined',
        ),
    ),
))
