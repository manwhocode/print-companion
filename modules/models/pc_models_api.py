def dispatch(self, ident, operation, payload):
    if operation == 'tower_packs':
        from ready_models import packs
        return packs(self,payload)
    if operation == 'ready_model_find':
        from ready_models import find_ready
        return find_ready(self, payload)
    if operation in ('ironing_save', 'ready_model'):
        from ready_models import save_ironing, send
        return save_ironing(self,payload) if operation == 'ironing_save' else send(self,payload)
    raise ValueError('Unknown operation')
