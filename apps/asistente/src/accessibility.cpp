#include "accessibility.h"

#include <QAccessible>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSet>

namespace
{
bool isControl(QAccessible::Role role)
{
    switch (role) {
    case QAccessible::Button:
    case QAccessible::ButtonMenu:
    case QAccessible::CheckBox:
    case QAccessible::ComboBox:
    case QAccessible::EditableText:
    case QAccessible::Link:
    case QAccessible::PageTab:
    case QAccessible::RadioButton:
    case QAccessible::Slider:
    case QAccessible::SpinBox:
    case QAccessible::Switch:
        return true;
    default:
        return false;
    }
}

void collect(QQuickItem *item, QList<QQuickItem *> &found)
{
    if (!item->isVisible() || !item->isEnabled()) {
        return;
    }
    found.append(item);
    for (QQuickItem *child : item->childItems()) {
        collect(child, found);
    }
}

// Todo por donde pasa Tab, empezando por el principio de la ventana.
QSet<QQuickItem *> reachable(QQuickWindow *window)
{
    QSet<QQuickItem *> reached;
    QQuickItem *item = window->contentItem()->nextItemInFocusChain(true);
    while (item && !reached.contains(item)) {
        reached.insert(item);
        item = item->nextItemInFocusChain(true);
    }
    return reached;
}

// Un control hecho de varias piezas (un desplegable) recibe el foco entero.
bool reachedWithin(QQuickItem *item, const QSet<QQuickItem *> &reached)
{
    for (; item; item = item->parentItem()) {
        if (reached.contains(item)) {
            return true;
        }
        const QAccessibleInterface *parent = item->parentItem() ? QAccessible::queryAccessibleInterface(item->parentItem()) : nullptr;
        if (!parent || !isControl(parent->role())) {
            return false;
        }
    }
    return false;
}

bool inReachedList(QQuickItem *item, const QSet<QQuickItem *> &reached)
{
    for (QQuickItem *parent = item->parentItem(); parent; parent = parent->parentItem()) {
        if (parent->inherits("QQuickItemView")) {
            return reached.contains(parent);
        }
    }
    return false;
}
}

AccessibilityReport checkAccessibility(QQuickWindow *window)
{
    AccessibilityReport report;
    QList<QQuickItem *> items;
    collect(window->contentItem(), items);
    const QSet<QQuickItem *> reached = reachable(window);
    for (QQuickItem *item : std::as_const(items)) {
        const QAccessibleInterface *shown = QAccessible::queryAccessibleInterface(item);
        if (!shown || shown->state().invisible) {
            continue;
        }
        // Una fila que se puede pulsar o recorrer (Centro, Historial…) también tiene que decir qué es.
        const bool row = shown->role() == QAccessible::ListItem && item->inherits("QQuickAbstractButton");
        if (!row && !isControl(shown->role())) {
            continue;
        }
        ++report.controls;
        const QString name = shown->text(QAccessible::Name).trimmed();
        const QString what = QString::fromLatin1(item->metaObject()->className()) + QStringLiteral(" «") + name + QStringLiteral("»");
        if (name.isEmpty()) {
            report.problems.append(what + QStringLiteral(": no tiene nombre (Accessible.name)"));
        }
        // A las filas de una lista se llega con las flechas, y a la lista, con Tab.
        if (!reachedWithin(item, reached) && !(row && inReachedList(item, reached))) {
            report.problems.append(what + QStringLiteral(": no se llega con Tab"));
        }
    }
    return report;
}
