#!/usr/bin/env bash
# Script de inicialização do seu assistente ULTRON & FRIDAY
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
cd "$DIR"

# Auto-recupera libxcb-cursor0 localmente se não estiver instalada no Ubuntu (sem exigir sudo)
LOCAL_LIB="$DIR/lib/usr/lib/x86_64-linux-gnu"
if ! ldconfig -p 2>/dev/null | grep -q "libxcb-cursor.so.0"; then
    if [ ! -f "$LOCAL_LIB/libxcb-cursor.so.0.0.0" ] && command -v apt >/dev/null 2>&1 && command -v dpkg-deb >/dev/null 2>&1; then
        TMP_DEB="$(mktemp -d)"
        (cd "$TMP_DEB" && apt download libxcb-cursor0 >/dev/null 2>&1 && dpkg-deb -x libxcb-cursor0*.deb "$DIR/lib") || true
        rm -rf "$TMP_DEB"
    fi
fi

if [ -d "$LOCAL_LIB" ]; then
    export LD_LIBRARY_PATH="$LOCAL_LIB:${LD_LIBRARY_PATH:-}"
fi

# Tenta X11 (xcb) primeiro e faz fallback automático para Wayland se necessário
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb;wayland}"

# Ativa o ambiente virtual
source "$DIR/venv/bin/activate"

# Inicia a aplicação isolando PYTHONPATH externo (ex: ROS)
exec env -u PYTHONPATH "$DIR/venv/bin/python" "$DIR/main.py" "$@"
