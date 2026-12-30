"""Review relocations across categories."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='transfer_category',
    title='Relocation by category',
    description='Review relocations across categories.',
    source='transfers',
    roles=(
        'stock',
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
            'approved',
            'Approved records',
            'count',
            lambda row,ctx: row.get('status') == 'Approved',
        ),
        measure(
            'completed',
            'Completed records',
            'count',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
        measure(
            'completion',
            'Completed (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
    ),
))
