"""Request Windows system wakefulness only for the calling worker thread."""
import ctypes
import sys
import warnings
from contextlib import contextmanager

ES_CONTINUOUS=0x80000000
ES_SYSTEM_REQUIRED=0x00000001

def _windows_api():
    api=ctypes.windll.kernel32.SetThreadExecutionState
    api.argtypes=[ctypes.c_uint32]
    api.restype=ctypes.c_uint32
    return api

@contextmanager
def prevent_sleep(enabled=True,notify=None):
    """No display request, no power-plan changes; acquire/release on the same thread."""
    def report(message):
        if notify is not None:notify(message)
        else:warnings.warn(message,RuntimeWarning,stacklevel=2)
    if not enabled or sys.platform!='win32':
        yield False
        return
    api=None;active=False
    try:
        api=_windows_api()
        active=bool(api(ES_CONTINUOUS|ES_SYSTEM_REQUIRED))
        if not active:report('自動スリープ抑止に失敗しました。Windows電源設定を確認してください。')
    except (OSError,AttributeError) as e:
        report('自動スリープ抑止APIエラー: '+str(e))
    try:
        yield active
    finally:
        if active:
            try:
                if not api(ES_CONTINUOUS):report('自動スリープ抑止の解除に失敗しました。')
            except (OSError,AttributeError) as e:
                report('自動スリープ抑止解除エラー: '+str(e))
