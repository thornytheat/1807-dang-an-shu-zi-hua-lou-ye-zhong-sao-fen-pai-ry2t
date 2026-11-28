from .contracts import rescan_Signals

rescan_FEATURE_NAMES = ('leaf_count', 'blank_count', 'splice_count', 'skew_band', 'sheet_density', 'lost_separator', 'seam_risk', 'skew_splice')


def rescan_derive(values):
    rescan_leaf_count, rescan_blank_count, rescan_splice_count, rescan_skew_band = rescan_scaled_inputs(values)
    rescan_sheet_density = rescan_blank_count/(.4+rescan_leaf_count)
    rescan_lost_separator = rescan_leaf_count*rescan_splice_count
    rescan_seam_risk = rescan_blank_count*rescan_splice_count
    rescan_skew_splice = rescan_splice_count*rescan_skew_band
    return (rescan_leaf_count, rescan_blank_count, rescan_splice_count, rescan_skew_band,
            rescan_sheet_density, rescan_lost_separator, rescan_seam_risk, rescan_skew_splice)


def rescan_signal_row(ticket):
    rescan_derived = rescan_derive(ticket.readings)
    return rescan_Signals(ticket.reference, ticket.area, rescan_derived, ticket.readings, ticket.outcome, ticket.censored)


def rescan_scaled_inputs(values):
    rescan_leaf_count, rescan_blank_count, rescan_splice_count, rescan_skew_band = values
    rescan_leaf_count_fraction = (rescan_leaf_count - 8.) / (62. - 8.)
    rescan_blank_count_fraction = (rescan_blank_count - 0.) / (13. - 0.)
    rescan_splice_count_fraction = (rescan_splice_count - 0.) / (8. - 0.)
    rescan_skew_band_fraction = (rescan_skew_band - 1.) / (16. - 1.)
    return rescan_leaf_count_fraction, rescan_blank_count_fraction, rescan_splice_count_fraction, rescan_skew_band_fraction


def rescan_feature_facts(values):
    rescan_normalized = rescan_scaled_inputs(values)
    rescan_calculated = rescan_derive(values)
    return [{'field': name, 'raw': raw, 'position': round(rescan_pos, 4), 'derived': round(rescan_mix, 5)}
            for name, raw, rescan_pos, rescan_mix in zip(rescan_FEATURE_NAMES[:4], values, rescan_normalized, rescan_calculated[4:], strict=True)]
