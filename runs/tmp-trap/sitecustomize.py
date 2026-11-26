import builtins
_real = builtins.__import__
def _trap(name, *a, **k):
    if name == 'imp':
        import traceback
        print('--- import imp called from ---')
        traceback.print_stack()
    return _real(name, *a, **k)
builtins.__import__ = _trap
