def dispatch(self, ident, operation, payload):
    if operation == 'internet_speed':
        from internet_speed import meter
        return meter.request(self, payload)
    raise ValueError('Unknown operation')
