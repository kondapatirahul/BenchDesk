"""Measure days between plan creation and completion."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='maintenance_completed',
    title='Completed service cycle time',
    description='Measure days between plan creation and completion.',
    source='maintenance',
    roles=(
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='completed',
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
            'cycle_days',
            'Mean completed days',
            'mean',
            lambda row,ctx: duration(row.get('created'),row.get('completed')),
        ),
    ),
))
