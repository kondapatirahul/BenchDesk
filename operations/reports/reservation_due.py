"""Review approved reservations by start window."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='reservation_due',
    title='Upcoming approved reservations',
    description='Review approved reservations by start window.',
    source='reservations',
    roles=(
        'member',
        'staff',
    ),
    dimension='Start window',
    group=lambda row,ctx: schedule_band(row.get('starts'),ctx['as_of']),
    date_field='starts',
    include=lambda row,ctx: row.get('status')=='Approved',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'approved',
            'Approved records',
            'count',
            lambda row,ctx: row.get('status') == 'Approved',
        ),
        measure(
            'days_planned',
            'Mean reserved days',
            'mean',
            lambda row,ctx: (duration(row.get('starts'),row.get('ends'))+1) if duration(row.get('starts'),row.get('ends')) is not None else None,
        ),
    ),
))
