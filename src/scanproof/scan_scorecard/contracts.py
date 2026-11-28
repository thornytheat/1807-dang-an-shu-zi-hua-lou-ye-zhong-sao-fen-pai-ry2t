from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class rescan_Calibration:
    bias: float
    slope: float
    radius: float
    count: int
    status: str
    classification: bool

    def apply(self, forecast):
        value = self.bias + self.slope * forecast
        return max(0., min(1., value)) if self.classification else max(0., value)

    def band(self, forecast):
        adjusted = self.apply(forecast)
        low = max(0., adjusted - self.radius)
        high = min(1., adjusted + self.radius) if self.classification else adjusted + self.radius
        return low, high

    def public(self):
        return dict(offset=self.bias, scale=self.slope, residual_width=self.radius,
                    samples=self.count, status=self.status)

@dataclass(frozen=True, slots=True)
class rescan_Validation:
    metric: str
    model: float | None
    baseline: float | None
    count: int
    positive: int
    covered: int
    average_precision: float | None
    strata: tuple[dict, ...]

    def public(self):
        return {'metric': self.metric, 'model': self.model, 'baseline': self.baseline,
                'count': self.count, 'positives': self.positive, 'covered': self.covered,
                'average_precision': self.average_precision, 'strata': list(self.strata)}


@dataclass(frozen=True, slots=True)
class rescan_Release:
    area: str
    decision: str
    mapping: rescan_Calibration
    observed: int
    confirmed: int
    global_misses: int | None
    area_misses: int | None
    local_status: str
    detail: str

    @property
    def manual(self):
        return self.decision == 'AREA_MANUAL_REVIEW'

    def public(self):
        return {'area': self.area, 'decision': self.decision, 'observed': self.observed,
                'confirmed': self.confirmed, 'global_misses': self.global_misses,
                'area_misses': self.area_misses, 'local_status': self.local_status,
                'detail': self.detail, 'mapping': self.mapping.public()}


@dataclass(frozen=True, slots=True)
class rescan_ReleasePlan:
    releases: tuple[rescan_Release, ...]
    global_only_error: float | None
    released_error: float | None

    def mapping_for(self, area):
        return {release.area: release.mapping for release in self.releases}[area]

    def review_areas(self):
        return frozenset(release.area for release in self.releases if release.manual)

    def public(self):
        return {'decisions': [release.public() for release in self.releases],
                'library_global_error': self.global_only_error,
                'library_released_error': self.released_error}
