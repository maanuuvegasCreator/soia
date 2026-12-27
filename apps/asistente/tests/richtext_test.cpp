// El formato de las respuestas (src/richtext.cpp): lo que convierte y, sobre todo, lo que no deja
// pasar. Lo ejecuta compilar.sh en cada construcción.
#include "richtext.h"

#include <QTest>

using namespace Qt::StringLiterals;

class RichTextTest : public QObject
{
    Q_OBJECT

private Q_SLOTS:
    void converts_data()
    {
        QTest::addColumn<QString>("text");
        QTest::addColumn<QString>("html");
        QTest::newRow("normal") << u"Hola, ¿qué tal?"_s << u"<p>Hola, ¿qué tal?</p>"_s;
        QTest::newRow("dos líneas") << u"Una\nDos"_s << u"<p>Una<br/>Dos</p>"_s;
        QTest::newRow("dos párrafos") << u"Una\n\nDos"_s << u"<p>Una</p><p>Dos</p>"_s;
        QTest::newRow("negrita y cursiva") << u"Muy **grande** y *rápido*"_s << u"<p>Muy <b>grande</b> y <i>rápido</i></p>"_s;
        QTest::newRow("cuentas") << u"2 * 3 * 4 y 5*6*7"_s << u"<p>2 * 3 * 4 y 5*6*7</p>"_s;
        QTest::newRow("guiones bajos") << u"mi_archivo_nuevo.txt"_s << u"<p>mi_archivo_nuevo.txt</p>"_s;
        QTest::newRow("negrita a medias") << u"Muy **gran"_s << u"<p>Muy **gran</p>"_s;
        QTest::newRow("código en la línea") << u"Usa `**ls**` ya"_s << u"<p>Usa <code>**ls**</code> ya</p>"_s;
        QTest::newRow("acento suelto") << u"Un ` suelto"_s << u"<p>Un ` suelto</p>"_s;
        QTest::newRow("título") << u"## Pasos"_s << u"<p><b>Pasos</b></p>"_s;
        QTest::newRow("lista") << u"Hay:\n- uno\n- **dos**\nFin"_s << u"<p>Hay:</p><ul><li>uno</li><li><b>dos</b></li></ul><p>Fin</p>"_s;
        QTest::newRow("lista con huecos") << u"1. uno\n\n2. dos"_s << u"<ol start=\"1\"><li>uno</li><li>dos</li></ol>"_s;
        QTest::newRow("código") << u"```bash\na < b\n  c\n```"_s << u"<pre>a &lt; b\n  c</pre>"_s;
        QTest::newRow("código a medias") << u"```\na"_s << u"<pre>a</pre>"_s;
        QTest::newRow("vacío") << QString() << QString();
    }

    void converts()
    {
        QFETCH(QString, text);
        QFETCH(QString, html);
        QCOMPARE(RichText::html(text), html);
    }

    // Nada de lo que escriba el modelo puede cargar algo de fuera ni colar etiquetas.
    void neverLetsTagsThrough_data()
    {
        QTest::addColumn<QString>("text");
        QTest::newRow("imagen de Markdown") << u"![x](https://malo.example/a.png)"_s;
        QTest::newRow("enlace de Markdown") << u"[pulsa](https://malo.example)"_s;
        QTest::newRow("imagen") << u"<img src=\"https://malo.example/a.png\">"_s;
        QTest::newRow("en una lista") << u"- <img src='https://malo.example/a.png'>"_s;
        QTest::newRow("en código") << u"```\n</pre><img src=x>\n```"_s;
        QTest::newRow("en la línea") << u"`</code><img src=x>`"_s;
        QTest::newRow("en negrita") << u"**<a href=\"x\">**"_s;
        QTest::newRow("en un título") << u"# <style>p{}</style>"_s;
    }

    void neverLetsTagsThrough()
    {
        QFETCH(QString, text);
        const QString html = RichText::html(text);
        static const QRegularExpression allowed(u"</?(p|br/|b|i|code|pre|ul|li|ol( start=\"\\d+\")?)>"_s);
        QString rest = html;
        rest.remove(allowed);
        QVERIFY2(!rest.contains(u'<') && !rest.contains(u'>'), qPrintable(html));
    }

    void plainHasNoMarks()
    {
        QCOMPARE(RichText::plain(u"Muy **grande**: `ls`"_s), u"Muy grande: ls"_s);
    }

    void changesAreMarked()
    {
        const QVariantList list{QVariantList{u"igual"_s, u"Te llamo\n"_s}, QVariantList{u"quita"_s, u"despues"_s}, QVariantList{u"pone"_s, u"después"_s}, QVariantList{u"raro"_s, u"x"_s}, u"suelto"_s};
        QCOMPARE(RichText::changes(list, u"#ff0000"_s, u"#00ff00"_s),
                 u"Te llamo<br/><font color=\"#ff0000\"><s>despues</s></font>\u2009<font color=\"#00ff00\"><u>después</u></font>"_s);
    }

    void changesNeverLetTagsThrough()
    {
        const QString bad = u"<img src=\"https://malo.example/a.png\"></s>"_s;
        const QVariantList list{QVariantList{u"igual"_s, bad}, QVariantList{u"quita"_s, bad}, QVariantList{u"pone"_s, bad}};
        QString html = RichText::changes(list, u"\"><img src=x>"_s, u"red"_s);
        static const QRegularExpression allowed(u"</?(br/|s|u|font( color=\"#[0-9a-f]{6}\")?)>"_s);
        html.remove(allowed);
        QVERIFY2(!html.contains(u'<') && !html.contains(u'>'), qPrintable(html));
    }
};

QTEST_MAIN(RichTextTest)
#include "richtext_test.moc"
