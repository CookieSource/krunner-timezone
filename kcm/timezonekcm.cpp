#include <KCModule>
#include <KConfigGroup>
#include <KLocalizedString>
#include <KPluginFactory>
#include <KSharedConfig>

#include <QGroupBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QRegularExpression>
#include <QSet>
#include <QVBoxLayout>

namespace {
constexpr auto RUNNER_ID = "timezone";
constexpr auto DEFAULT_TRIGGER = "timezone";

QStringList defaultZones()
{
    return {QStringLiteral("UTC")};
}

QString normalizeTrigger(const QString &value)
{
    QString normalized = value.trimmed();
    if (normalized.endsWith(QLatin1Char(':'))) {
        normalized.chop(1);
    }
    return normalized.trimmed();
}

QStringList splitTriggers(const QString &text)
{
    const QString trimmed = text.trimmed();
    if (trimmed.isEmpty()) {
        return {};
    }

    const QRegularExpression splitter(QStringLiteral("[,;\\s]+"));
    QStringList parts = trimmed.split(splitter, Qt::SkipEmptyParts);
    QStringList cleaned;
    QSet<QString> seen;
    for (const QString &part : parts) {
        QString value = normalizeTrigger(part);
        if (value.isEmpty() || seen.contains(value)) {
            continue;
        }
        seen.insert(value);
        cleaned.append(value);
    }
    return cleaned;
}

QStringList splitZones(const QString &text)
{
    const QString trimmed = text.trimmed();
    if (trimmed.isEmpty()) {
        return {};
    }

    const QRegularExpression splitter(QStringLiteral("[,;\\s]+"));
    QStringList parts = trimmed.split(splitter, Qt::SkipEmptyParts);
    QStringList cleaned;
    QSet<QString> seen;
    for (const QString &part : parts) {
        QString value = part.trimmed();
        if (value.isEmpty() || seen.contains(value)) {
            continue;
        }
        seen.insert(value);
        cleaned.append(value);
    }
    return cleaned;
}

QString zonesToText(const QStringList &zones)
{
    return zones.join(QStringLiteral("\n"));
}

QString zonesToConfigValue(const QStringList &zones)
{
    return zones.join(QStringLiteral(", "));
}
} // namespace

class TimezoneKcm : public KCModule
{
    Q_OBJECT

public:
    explicit TimezoneKcm(QObject *parent, const KPluginMetaData &metaData)
        : KCModule(parent, metaData)
    {
        auto *layout = new QVBoxLayout(widget());
        layout->setContentsMargins(0, 0, 0, 0);

        auto *triggerBox = new QGroupBox(i18n("Trigger words"), widget());
        auto *triggerLayout = new QVBoxLayout(triggerBox);

        m_triggerEdit = new QLineEdit(triggerBox);
        m_triggerEdit->setPlaceholderText(i18n("Example: %1", QString::fromLatin1(DEFAULT_TRIGGER)));
        triggerLayout->addWidget(m_triggerEdit);

        auto *triggerHint = new QLabel(i18n("Separate multiple trigger words with spaces or commas."), triggerBox);
        triggerHint->setWordWrap(true);
        triggerLayout->addWidget(triggerHint);

        layout->addWidget(triggerBox);

        auto *zonesBox = new QGroupBox(i18n("Time zones"), widget());
        auto *zonesLayout = new QVBoxLayout(zonesBox);

        m_zonesEdit = new QPlainTextEdit(zonesBox);
        m_zonesEdit->setPlaceholderText(i18n("Example: %1", zonesToConfigValue(defaultZones())));
        zonesLayout->addWidget(m_zonesEdit);

        auto *zonesHint = new QLabel(
            i18n("IANA names use Region/City (not country codes). Examples: America/New_York, Europe/Berlin, "
                 "Asia/Tokyo."),
            zonesBox);
        zonesHint->setWordWrap(true);
        zonesLayout->addWidget(zonesHint);

        layout->addWidget(zonesBox);
        layout->addStretch(1);

        connect(m_triggerEdit, &QLineEdit::textChanged, this, [this]() {
            setNeedsSave(true);
        });
        connect(m_zonesEdit, &QPlainTextEdit::textChanged, this, [this]() {
            setNeedsSave(true);
        });
    }

    void load() override
    {
        const auto krunnerConfig = KSharedConfig::openConfig(QStringLiteral("krunnerrc"));
        KConfigGroup runnersGroup(krunnerConfig, QStringLiteral("Runners"));
        KConfigGroup runnerGroup(&runnersGroup, QString::fromLatin1(RUNNER_ID));

        QStringList triggers = runnerGroup.readEntry(QStringLiteral("TriggerWords"), QStringList());
        const QStringList fallbackTriggers = {QString::fromLatin1(DEFAULT_TRIGGER)};
        m_triggerEdit->setText((triggers.isEmpty() ? fallbackTriggers : triggers).join(QLatin1Char(' ')));

        const auto tzConfig = KSharedConfig::openConfig(QStringLiteral("krunner-timezone.ini"));
        KConfigGroup tzGroup(tzConfig, QStringLiteral("timezone"));
        QStringList zones = splitZones(tzGroup.readEntry(QStringLiteral("zones"), QString()));
        if (zones.isEmpty()) {
            zones = defaultZones();
        }
        m_zonesEdit->setPlainText(zonesToText(zones));

        setNeedsSave(false);
        KCModule::load();
    }

    void save() override
    {
        const auto krunnerConfig = KSharedConfig::openConfig(QStringLiteral("krunnerrc"));
        KConfigGroup runnersGroup(krunnerConfig, QStringLiteral("Runners"));
        KConfigGroup runnerGroup(&runnersGroup, QString::fromLatin1(RUNNER_ID));

        const QStringList triggers = splitTriggers(m_triggerEdit->text());
        if (triggers.isEmpty()) {
            runnerGroup.deleteEntry(QStringLiteral("TriggerWords"));
        } else {
            runnerGroup.writeEntry(QStringLiteral("TriggerWords"), triggers);
        }
        runnerGroup.sync();
        krunnerConfig->sync();

        const auto tzConfig = KSharedConfig::openConfig(QStringLiteral("krunner-timezone.ini"));
        KConfigGroup tzGroup(tzConfig, QStringLiteral("timezone"));

        const QStringList zones = splitZones(m_zonesEdit->toPlainText());
        if (zones.isEmpty()) {
            tzGroup.deleteEntry(QStringLiteral("zones"));
        } else {
            tzGroup.writeEntry(QStringLiteral("zones"), zonesToConfigValue(zones));
        }
        tzGroup.sync();
        tzConfig->sync();

        setNeedsSave(false);
        KCModule::save();
    }

    void defaults() override
    {
        m_triggerEdit->setText(QString::fromLatin1(DEFAULT_TRIGGER));
        m_zonesEdit->setPlainText(zonesToText(defaultZones()));
        setNeedsSave(true);
        KCModule::defaults();
    }

private:
    QLineEdit *m_triggerEdit = nullptr;
    QPlainTextEdit *m_zonesEdit = nullptr;
};

K_PLUGIN_CLASS_WITH_JSON(TimezoneKcm, "kcm_krunner_timezone.json")

#include "timezonekcm.moc"
