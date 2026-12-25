// Qué texto seleccionado se ofrece (src/selectedtext.cpp). Lo ejecuta compilar.sh en cada construcción.
#include "selectedtext.h"

#include <QMimeData>
#include <QTest>

using namespace Qt::StringLiterals;

class SelectedTextTest : public QObject
{
    Q_OBJECT

private Q_SLOTS:
    void givesTheTextAsItIs()
    {
        QMimeData data;
        data.setText(u"  Hola,\n\nAna. "_s);
        QCOMPARE(SelectedText::usable(&data), u"  Hola,\n\nAna. "_s);
    }

    void ignoresWhatIsNotText()
    {
        QCOMPARE(SelectedText::usable(nullptr), QString());
        QMimeData data;
        QCOMPARE(SelectedText::usable(&data), QString());
        data.setData(u"image/png"_s, "x");
        QCOMPARE(SelectedText::usable(&data), QString());
        data.setText(u" \n "_s);
        QCOMPARE(SelectedText::usable(&data), QString());
    }

    // KeePassXC y otros gestores marcan así lo que copian.
    void neverOffersAPassword()
    {
        QMimeData data;
        data.setText(u"no se debe ver"_s);
        data.setData(u"x-kde-passwordManagerHint"_s, "secret");
        QCOMPARE(SelectedText::usable(&data), QString());
    }

    void knowsHowMuchFits()
    {
        QVERIFY(!SelectedText::tooLong(QString(SelectedText::MaxText, u'a')));
        QVERIFY(SelectedText::tooLong(QString(SelectedText::MaxText + 1, u'a')));
    }
};

QTEST_MAIN(SelectedTextTest)
#include "selectedtext_test.moc"
