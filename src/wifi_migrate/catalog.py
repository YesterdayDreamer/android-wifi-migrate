"""Inspect same-name records without discarding alternative credentials."""
from collections import defaultdict

from .core import app_record, qr_values


def classify(records):
    groups = defaultdict(list)
    for row in records:
        groups[row['ssid']].append(row)
    labels = {}
    for group in groups.values():
        if len(group) == 1:
            continue
        same_security = defaultdict(set)
        for row in group:
            same_security[tuple(row['security_types'])].add(row['password'])
        if any(len(keys) > 1 for keys in same_security.values()):
            label = '密码冲突'
        elif len(same_security) > 1:
            label = '同名不同认证'
        else:
            equivalent = [
                {key: value for key, value in row.items() if key not in ('id', 'source')}
                for row in group
            ]
            label = '重复记录' if all(item == equivalent[0] for item in equivalent) else '同名不同配置'
        labels.update((row['id'], label) for row in group)
    return labels


def portability(row):
    values, reason = qr_values(row)
    if reason == 'missing_or_masked_key':
        return '需补全密钥'
    if reason == 'wpa2_compatibility_only':
        return '扫码仅兼容 WPA2'
    if values is not None:
        return '可生成二维码'
    if app_record(row) is not None:
        return '仅 App 候选'
    return '需手动核对'


class CatalogIndex:
    """Search and sort the displayed fields without copying credentials into the index."""

    def __init__(self, records):
        labels = classify(records)
        self.same_names = set(labels)
        self.values = {
            row['id']: (row['ssid'], ', '.join(row['security']), labels.get(row['id']) or portability(row))
            for row in records
        }
        self._keys = {key: tuple(value.casefold() for value in values)
                      for key, values in self.values.items()}
        self._orders = {}

    def matching(self, query='', same_name=False, column=0, reverse=False):
        order = column, reverse
        if order not in self._orders:
            def field(key):
                if column == 2:
                    return (key in self.same_names, self._keys[key][column])
                return self._keys[key][column]
            self._orders[order] = sorted(self._keys, key=field, reverse=reverse)
        ordered = self._orders[order]
        if not query and not same_name:
            return ordered
        needle = query.casefold()
        matches = []
        for key in ordered:
            name, security, status = self._keys[key]
            if (not same_name or key in self.same_names) and (needle in name or needle in security or needle in status):
                matches.append(key)
        return matches
