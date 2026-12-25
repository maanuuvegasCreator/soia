#include "selectedtext.h"

#include <QClipboard>
#include <QGuiApplication>
#include <QMimeData>

using namespace Qt::StringLiterals;

SelectedText::SelectedText(QObject *parent)
    : QObject(parent)
{
    // Al dar el teclado a la ventana, el escritorio le cuenta qué hay seleccionado, a veces un
    // instante después. Sin el teclado no se mira nunca, tampoco en X11, que sí dejaría.
    connect(
        QGuiApplication::clipboard(),
        &QClipboard::selectionChanged,
        this,
        [this] {
            if (QGuiApplication::focusWindow() != nullptr) {
                read();
            }
        },
        Qt::QueuedConnection);
}

void SelectedText::read()
{
    const QClipboard *clipboard = QGuiApplication::clipboard();
    // Lo que se seleccione en la propia barra no cuenta.
    if (!clipboard->supportsSelection() || clipboard->ownsSelection()) {
        return;
    }
    Q_EMIT found(usable(clipboard->mimeData(QClipboard::Selection)));
}

QString SelectedText::usable(const QMimeData *data)
{
    // Los gestores de contraseñas marcan así lo que no debe guardar ni enseñar nadie.
    if (data == nullptr || !data->hasText() || data->data(u"x-kde-passwordManagerHint"_s) == "secret") {
        return {};
    }
    const QString text = data->text();
    return text.trimmed().isEmpty() ? QString() : text;
}

bool SelectedText::tooLong(const QString &text)
{
    return text.size() > MaxText;
}

void SelectedText::copy(const QString &text)
{
    QGuiApplication::clipboard()->setText(text);
}
