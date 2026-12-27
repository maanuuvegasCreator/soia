#include "richtext.h"

#include <QClipboard>
#include <QColor>
#include <QGuiApplication>
#include <QRegularExpression>
#include <QStringList>
#include <QTextDocumentFragment>

using namespace Qt::StringLiterals;

namespace
{
// Negrita y cursiva de un trozo sin código, ya escapado.
QString emphasis(QString text)
{
    static const QRegularExpression bold(u"\\*\\*(?=\\S)(.+?)(?<=\\S)\\*\\*"_s);
    // La cursiva, solo si no puede ser otra cosa: «2 * 3 * 4» se queda como está.
    static const QRegularExpression italic(u"(?<![\\w*])\\*(?=[^\\s*])([^*]+?)(?<=[^\\s*])\\*(?![\\w*])"_s);
    text.replace(bold, u"<b>\\1</b>"_s);
    return text.replace(italic, u"<i>\\1</i>"_s);
}

// Una línea: se escapa entera y lo que va entre `acentos` no lleva más formato.
QString line(const QString &text)
{
    const QStringList parts = text.toHtmlEscaped().split(u'`');
    if (parts.size() % 2 == 0) {
        return emphasis(parts.join(u'`')); // un acento suelto no abre nada
    }
    QString out;
    for (qsizetype i = 0; i < parts.size(); ++i) {
        out += i % 2 == 0 ? emphasis(parts[i]) : u"<code>"_s + parts[i] + u"</code>"_s;
    }
    return out;
}
}

RichText::RichText(QObject *parent)
    : QObject(parent)
{
}

QString RichText::html(const QString &text)
{
    static const QRegularExpression bullet(u"^\\s*[-*•]\\s+(.+)$"_s);
    static const QRegularExpression number(u"^\\s*(\\d{1,3})[.)]\\s+(.+)$"_s);
    static const QRegularExpression heading(u"^\\s*#{1,6}\\s+(.+)$"_s);

    QString out;
    QString list; // la lista abierta: «ul», «ol» o nada
    QStringList paragraph;
    QStringList code;
    bool inCode = false;

    const auto closeParagraph = [&] {
        if (!paragraph.isEmpty()) {
            out += u"<p>"_s + paragraph.join(u"<br/>"_s) + u"</p>"_s;
            paragraph.clear();
        }
    };
    const auto closeList = [&] {
        if (!list.isEmpty()) {
            out += u"</"_s + list + u'>';
            list.clear();
        }
    };
    const auto closeCode = [&] {
        out += u"<pre>"_s + code.join(u'\n').toHtmlEscaped() + u"</pre>"_s;
        code.clear();
        inCode = false;
    };
    const auto item = [&](const QString &kind, const QString &start, const QString &content) {
        closeParagraph();
        if (list != kind) {
            closeList();
            out += u'<' + kind + start + u'>';
            list = kind;
        }
        out += u"<li>"_s + line(content) + u"</li>"_s;
    };

    const QStringList lines = text.split(u'\n');
    for (const QString &raw : lines) {
        if (raw.trimmed().startsWith(u"```"_s)) {
            if (inCode) {
                closeCode();
            } else {
                closeParagraph();
                closeList();
                inCode = true;
            }
            continue;
        }
        if (inCode) {
            code << raw;
            continue;
        }
        if (raw.trimmed().isEmpty()) {
            closeParagraph(); // una lista sigue abierta: a veces hay líneas vacías entre sus puntos
            continue;
        }
        if (const auto m = bullet.match(raw); m.hasMatch()) {
            item(u"ul"_s, QString(), m.captured(1));
        } else if (const auto m = number.match(raw); m.hasMatch()) {
            item(u"ol"_s, u" start=\"%1\""_s.arg(m.captured(1).toInt()), m.captured(2));
        } else {
            closeList();
            const auto title = heading.match(raw);
            paragraph << (title.hasMatch() ? u"<b>"_s + line(title.captured(1)) + u"</b>"_s : line(raw));
        }
    }
    if (inCode) {
        closeCode(); // todavía se está escribiendo
    }
    closeParagraph();
    closeList();
    return out;
}

QString RichText::plain(const QString &text)
{
    return QTextDocumentFragment::fromHtml(html(text)).toPlainText();
}

void RichText::copy(const QString &text)
{
    QGuiApplication::clipboard()->setText(plain(text));
}

QString RichText::changes(const QVariantList &list, const QString &removed, const QString &added)
{
    const auto marked = [](const QString &tag, const QString &color, const QString &text) {
        // El nombre pasa por QColor: así no puede colarse nada en la etiqueta.
        return u"<font color=\"%1\"><%2>"_s.arg(QColor(color).name(), tag) + text + u"</%1></font>"_s.arg(tag);
    };
    QString out;
    bool afterRemoved = false;
    for (const QVariant &entry : list) {
        const QVariantList change = entry.toList();
        if (change.size() != 2) {
            continue;
        }
        const QString kind = change[0].toString();
        const QString text = change[1].toString().toHtmlEscaped().replace(u'\n', u"<br/>"_s);
        if (kind == u"igual"_s) {
            out += text;
        } else if (kind == u"quita"_s) {
            out += marked(u"s"_s, removed, text);
        } else if (kind == u"pone"_s) {
            // Un espacio fino, para que no se lean juntas la palabra tachada y la nueva.
            out += (afterRemoved ? u"\u2009"_s : QString()) + marked(u"u"_s, added, text);
        }
        afterRemoved = kind == u"quita"_s;
    }
    return out;
}
