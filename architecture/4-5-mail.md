---
title: "The server: mail"
objective: 'How the server turns "send this person an email" into a delivered message: two ways to write an email, one delivery library, a queue in the cloud, and a catcher on your own machine.'
status: read from code, not run
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: Docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
---

<!-- chapter: Start here -->

The server sends email for verification links, login alerts, invitations and bills. All of it is written in one of two ways, and all of it leaves through one small library.

**The short version:**

- **There are two ways to write an email, an old one and a new one (FACT).** The old one is a single class, `HandlebarsMailService`, with one method per email. The new one is the `Mailer`: each email is a small class with two template files next to it.
- **The old way is marked obsolete, and still covers most kinds of email (FACT).** It has 67 emails. The new way has 21 mail classes, of which 14 are used today.
- **Both ways end the same (FACT).** They build a `MailMessage` (recipients, subject, an HTML body, a text body) and hand it to the delivery service.
- **The delivery service is chosen once, the first time something needs it, from which keys are set (FACT).** The choices are Amazon SES, Amazon SES together with SendGrid, an SMTP server, or nothing. SES and SendGrid are paid services that send email for you. SMTP is the standard protocol for handing a message to any mail server. There is no "cloud" or "self-hosted" switch in that choice.
- **A delivery is tried twice, two seconds apart (FACT).** Then it throws. For mail sent at once, the error reaches the code that asked for the email; for queued mail, the loop that reads the queue logs it.
- **Only the cloud has a mail queue, and only seven emails use it (FACT).** Everything else is rendered and sent at once, by the code that asked for it: a request or a scheduled job.
- **On a developer's machine every email goes to MailCatcher (FACT).** It is a small program that accepts mail and shows it on a web page at `http://localhost:1080`. Nothing reaches a real mailbox.
- **The Platform team owns the machinery, not the emails (FACT, `CODEOWNERS`).** The rendering code, the queue code and the delivery library are Platform's. Each email belongs to the team whose folder it is in.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means read in the code or in Bitwarden's docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Nothing on this page was run: no email was sent and no template was built.
```

```callout tone=decision title="If you only work on the clients"
You can skip almost all of this page. One thing is worth keeping: when you run a server locally and a flow needs an email (a verification link, a login code for a new device), the email is waiting in MailCatcher at `http://localhost:1080`. The chapter "On your machine, and self-hosted" has the details.
```

**The other server pages:** [The server map](4-0-server-map.md) · [Life of one request](4-1-request-life.md) · [Data access and migrations](4-2-data-and-migrations.md) · [Push and live notifications](4-3-push-and-notifications.md) · [Config and feature flags](4-4-config-and-flags.md) · [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md)

<!-- chapter: One email, two ways -->

Follow one email from the line of code that asks for it to the provider that delivers it. The figure has one switch, **The new Mailer**. On shows the new way to write an email, and off shows the old way.

```stepper figure=figures/4-mail-path.svg title="One email, two ways"
switch: The new Mailer
code: caller Server src/Core/Auth/UserFeatures/EmergencyAccess/Commands/DeleteEmergencyAccessCommand.cs | a caller on the new path, lines 135 to 147
code: mailfiles Server src/Core/Auth/UserFeatures/EmergencyAccess/Mail/EmergencyAccessRemoveGranteesMailView.cs | one mail class and its view
code: mailer Server src/Core/Platform/Mail/Mailer/Mailer.cs | 33 lines
code: legacy Server src/Core/Platform/Mail/HandlebarsMailService.cs | 1,698 lines
code: templates-old Server src/Core/MailTemplates/Handlebars | the old templates
code: queue Server src/Core/Platform/Mail/Enqueuing/AzureQueueMailService.cs | writes to the queue
code: admin Server src/Admin/HostedServices/AzureQueueMailHostedService.cs | reads the queue
code: delivery Server src/Libraries/MailDelivery/MailDeliveryServiceCollectionExtensions.cs | where the provider is chosen

# Feature code needs to send one email
parts: caller
key: Mail always starts in ordinary server code: a command, a service, a scheduled job, or a controller such as the PayPal and BitPay payment webhooks. No endpoint exists only to send mail.
changed: Nothing yet.

Examples: emergency contacts were removed from a user's account, or someone logged in from a device the server has not seen before.

# It fills in a small mail class
needs: switch
parts: caller mailfiles e-send mailer
key: On the new path, one email is one class. The caller creates it, sets the recipients and the data, and gives it to the `Mailer`.
changed: A mail object exists, with recipients, a subject and a view (the data for the templates).

The class and its two templates sit in the feature team's own folder, next to the code that sends it.

# It calls one method on the big mail service
off: It fills in a small mail class
parts: caller e-send legacy
key: On the old path, one email is one method on `HandlebarsMailService`. The caller passes plain arguments.
changed: The service has built a message with recipients and a subject, and a model (the data for the templates).

Example: `SendNewDeviceLoggedInEmail(email, deviceType, timestamp, ip)`. All 67 emails are methods of this one class. Its interface declares 69 methods: one email has two versions, and one method is the entry point the queue reader calls.

# The Mailer finds two templates by the class name
needs: switch
parts: mailfiles e-render mailer
key: The renderer looks for `<full class name>.html.hbs` and `<full class name>.text.hbs`. A missing template is an error.
changed: The message has an HTML body and a text body.

The templates were compiled into the server at build time. Nothing is read from disk at runtime, except on a self-hosted server that overrides a template.

# The service finds two templates by a string
off: The Mailer finds two templates by the class name
parts: templates-old e-load legacy
key: The method passes a name such as `"NewDeviceLoggedIn"`. The service looks for that name plus `.html.hbs` and `.text.hbs` in one central folder.
changed: The message has an HTML body and a text body.

If the name matches no template, the body is empty and no error is raised (INFERENCE from the code: it returns `null`).

# The Mailer hands the finished message straight on
needs: switch
parts: mailer e-message delivery
key: The new path has no queue. The email is sent before `SendEmail` returns.
changed: The delivery service has the message.

So a slow or failing mail provider slows or fails the code that asked for the email.

# Most emails go straight on. Seven wait in a queue.
off: The Mailer hands the finished message straight on
parts: legacy e-message delivery e-enqueue queue e-drain admin e-admin
key: Seven emails, most of them sent to many people at once, are put on a queue in the cloud. The Admin app takes them off and calls the same mail service to render and send them.
changed: The delivery service has the message, either now or a little later.

On a self-hosted server there is no queue: the "enqueue" call sends the email at once.

# The delivery service was picked on first use
parts: delivery
key: Which service this is depends only on which keys are configured: Amazon SES, SES with SendGrid, SMTP, or none.
changed: Nothing. The choice was made the first time this process needed the delivery service, and it does not change after that.

If nothing is configured, the service that is picked drops every message and reports success.

# It tries twice, then gives up
parts: delivery e-out provider
key: Two attempts, two seconds apart. After the second failure it throws `MailDeliveryException`.
changed: The provider has accepted the message, or the caller has an error.

What happens after the provider accepts it (bounces, spam filters, the inbox) is outside the server.
```

**What the figure leaves out (FACT):**

- **The Admin app is a separate process.** It has its own copy of the mail service and of the delivery service. The figure draws that code once.
- **Six applications register the mail services:** Api, Identity, Admin, Billing, Scim and Sso. Each one loads the same code. Notifications, Events, EventsProcessor and Icons do not register them. (INFERENCE: so they send no mail.)

<!-- chapter: The new way: one class per email -->

This is how every new email is supposed to be written. The example is the email a user gets when emergency contacts are removed from their account.

```filetree
. src/Core/Auth/UserFeatures/EmergencyAccess/Mail/ -- one email, in the Auth team's folder
.   EmergencyAccessRemoveGranteesMailView.cs -- the data and the subject, 19 lines
.   EmergencyAccessRemoveGranteesMailView.html.hbs -- the HTML body, 522 lines, generated and then committed
.   EmergencyAccessRemoveGranteesMailView.text.hbs -- the plain-text body, 7 lines, written by hand
. src/Core/MailTemplates/Mjml/emails/Auth/UserFeatures/EmergencyAccess/
.   emergency-access-remove-grantees.mjml -- the source the HTML body is generated from, 33 lines. MJML is a small markup language for email, explained two sections down
```

## The class

```code lang=csharp file="src/Core/Auth/UserFeatures/EmergencyAccess/Mail/EmergencyAccessRemoveGranteesMailView.cs, lines 5 to 19" hl=4,12-15
@note line=1: `: BaseMailView` means "extends BaseMailView". The view holds the values the templates can use.
@note line=4: `required` means the caller must set this property when creating the object. `IEnumerable<string>` is any sequence of strings, like `Iterable<string>`.
@note line=8: `=>` on a property makes it a read-only getter.
@note line=12: The mail class. The type in angle brackets ties it to its view.
@note line=14: `override` because the base class declares `Subject` and leaves it to each email.
public class EmergencyAccessRemoveGranteesMailView : BaseMailView
{

    public required IEnumerable<string> RemovedGranteeEmails { get; set; }
    // ReSharper disable once MemberCanBeMadeStatic.Global
#pragma warning disable CA1822
    // Handlebars needs it to be an instance variable to work properly.
    public string EmergencyAccessHelpPageUrl => "https://bitwarden.com/help/emergency-access/";
#pragma warning restore CA1822
}

public class EmergencyAccessRemoveGranteesMail : BaseMail<EmergencyAccessRemoveGranteesMailView>
{
    public override string Subject { get; set; } = "Emergency contacts removed";
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Auth/UserFeatures/EmergencyAccess/Mail/EmergencyAccessRemoveGranteesMailView.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Auth/UserFeatures/EmergencyAccess/Mail/EmergencyAccessRemoveGranteesMailView.cs#L5-L19)

## The text template

```code lang=handlebars file="src/Core/Auth/UserFeatures/EmergencyAccess/Mail/EmergencyAccessRemoveGranteesMailView.text.hbs, lines 1 to 7"
@note line=3: Handlebars is a template language. `{{name}}` prints a property of the view. `{{#each}}` loops.
The following emergency contacts have been removed from your account:

{{#each RemovedGranteeEmails}}
    {{this}}
{{/each}}

Learn more about emergency access at {{EmergencyAccessHelpPageUrl}}
```

## The caller

```code lang=csharp file="src/Core/Auth/UserFeatures/EmergencyAccess/Commands/DeleteEmergencyAccessCommand.cs, lines 135 to 147" hl=3-10,12
@note line=5: `[grantorEmail]` is a list with one item, like an array literal.
@note line=12: `mailer` is an `IMailer` that the framework handed to this class when it was created.
    private async Task SendGranteesRemovalNotificationToGrantorAsync(string grantorEmail, IEnumerable<string> granteeEmails)
    {
        var emailViewModel = new EmergencyAccessRemoveGranteesMail
        {
            ToEmails = [grantorEmail],
            View = new EmergencyAccessRemoveGranteesMailView
            {
                RemovedGranteeEmails = granteeEmails
            }
        };

        await mailer.SendEmail(emailViewModel);
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Auth/UserFeatures/EmergencyAccess/Commands/DeleteEmergencyAccessCommand.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Auth/UserFeatures/EmergencyAccess/Commands/DeleteEmergencyAccessCommand.cs#L135-L147)

## The Mailer itself

The whole class. It is the entire new path between "feature code" and "delivery".

```code lang=csharp file="src/Core/Platform/Mail/Mailer/Mailer.cs, lines 8 to 33" hl=5,24
@note line=1: The parentheses after the class name are a "primary constructor". The two parameters are in scope in every method of the class. That is close to TypeScript's `constructor(private x)`, with one difference: they are not members, so there is no `this.` in front of them.
@note line=3: `where T : BaseMailView` is a generic constraint, like `T extends BaseMailView`.
@note line=5: Render both templates from the view.
@note line=8: The only use of `MetaData` today: tell SendGrid to send even if the address is on its "do not send" list. Meant for account recovery and emailed codes. No mail class turns it on today.
@note line=24: Deliver now. There is no queue on this path.
public class Mailer(IMailRenderer renderer, IMailDeliveryService mailDeliveryService) : IMailer
{
    public async Task SendEmail<T>(BaseMail<T> message) where T : BaseMailView
    {
        var content = await renderer.RenderAsync(message.View);

        var metadata = new Dictionary<string, object>();
        if (message.IgnoreSuppressList)
        {
            metadata.Add("SendGridBypassListManagement", true);
        }

        var mailMessage = new MailMessage
        {
            ToEmails = message.ToEmails,
            ReplyToAddress = message.ReplyToAddress,
            Subject = message.Subject,
            MetaData = metadata,
            HtmlContent = content.html,
            TextContent = content.txt,
            Category = message.Category,
        };

        await mailDeliveryService.SendEmailAsync(mailMessage);
    }
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Platform/Mail/Mailer/Mailer.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Platform/Mail/Mailer/Mailer.cs#L8-L33)

## Where the HTML body comes from

Email programs need old-fashioned HTML built from nested tables. Rather than write that by hand, Bitwarden writes **MJML**, a small markup language for email, and compiles it to HTML.

```diagram title="From an MJML file to a template inside the server"
flowchart LR
  A["a .mjml file<br/>written by hand"] -->|"npm run build:hbs"| B["out/....html.hbs<br/>not committed"]
  B -->|"copied by hand,<br/>next to the view class"| C["....html.hbs<br/>committed"]
  D["....text.hbs<br/>written by hand"] --> E["compiled into Core<br/>when the server is built"]
  C --> E
```

- **The build is a Node script (FACT).** It is in `src/Core/MailTemplates/Mjml`, with its own `package.json`. `npm run build:hbs` writes `.html.hbs` files to an `out` folder that git ignores.
- **The copy is manual (FACT).** The folder's README says: "This build pipeline process is in progress and may need to be manually done at times."
- **Nothing checks that the committed HTML matches its MJML source (INFERENCE).** The only mentions of MJML under `.github` are `CODEOWNERS` and the dependency-update config.
- **The templates become part of the compiled server (FACT).** The project file embeds every `.hbs` file. The renderer finds a template by the view's full class name, which is why the files must sit next to the class and carry its name.
- **A missing template throws `FileNotFoundException` (FACT).** This is stricter than the old path.

**Adoption today (FACT, counted with `grep`):**

- **21 mail classes exist.** Their source MJML is spread over the teams: Admin Console, Auth, Billing and PAM. PAM is Bitwarden's privileged access management product.
- **14 of them are created somewhere in production code.** Example senders: the renewal emails from Billing, the three access emails from PAM.
- **7 are never created.** They are the organization invite and confirmation emails. Those emails still go out through the old service, using copies of the same templates. (INFERENCE: a move that is prepared and not switched on.)

<!-- chapter: The old way: one class for everything -->

Most of the server's email still works like this.

```code lang=csharp file="src/Core/Platform/Mail/HandlebarsMailService.cs, lines 762 to 778" hl=3,14,16
@note line=3: `$"...{deviceType}"` is string interpolation, like a template literal.
@note line=4: The model is a plain class with the values the templates can use.
@note line=14: `"NewDeviceLoggedIn"` is the template name. The service adds `.html` and `.text` and renders both.
@note line=16: Sent now, inside the login request.
    public async Task SendNewDeviceLoggedInEmail(string email, string deviceType, DateTime timestamp, string ip)
    {
        var message = CreateDefaultMessage($"New Device Logged In From {deviceType}", email);
        var model = new NewDeviceLoggedInModel
        {
            WebVaultUrl = _globalSettings.BaseServiceUri.VaultWithHash,
            SiteName = _globalSettings.SiteName,
            DeviceType = deviceType,
            TheDate = timestamp.ToLongDateString(),
            TheTime = timestamp.ToString("hh:mm:ss tt"),
            TimeZone = _utcTimeZoneDisplay,
            IpAddress = ip
        };
        await AddMessageContentAsync(message, "NewDeviceLoggedIn", model);
        message.Category = "NewDeviceLoggedIn";
        await _mailDeliveryService.SendEmailAsync(message);
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Platform/Mail/HandlebarsMailService.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Platform/Mail/HandlebarsMailService.cs#L762-L778)

**Who calls it (FACT).** When someone logs in from a device the server has not seen, `DeviceValidator` in the Identity application saves the device and then calls this method. It skips the email for accounts less than ten minutes old, and when the setting `disableEmailNewDevice` is on.

**How the old path differs from the new one (FACT unless marked):**

| | Old: `IMailService` | New: `IMailer` |
|---|---|---|
| One email is | a method on one 1,698-line class | a small class of its own |
| Templates live | in `src/Core/MailTemplates/Handlebars`, 82 HTML and 81 text | next to the mail class |
| A template is found by | a string name in the method | the class name |
| A missing template | gives an empty body, no error (INFERENCE) | throws |
| Queue | seven emails, in the cloud | never |
| Emails | 67 (69 methods on the interface) | 21 classes, 14 in use |
| Status | `[Obsolete]`: "All new emails should be sent with an IMailer implementation." | the way to write new email |

**Why it is being replaced (FACT, the folder's README):** "The resulting implementation cannot be owned by a single team (since all emails are in a single class), and as a result, anyone can edit any template without the appropriate team being informed."

**Things to know when you read old-path code (FACT):**

- **`IMailService.cs` is in `src/Core/Platform/Mail`,** although its C# namespace still says `Bit.Core.Services`. Search by file name, not by namespace.
- **Three of its methods have no caller** in the server's source folders: `SendOrganizationInviteEmailsAsync`, `SendFamiliesForEnterpriseRedeemedEmailsAsync`, and the version of `SendInvoiceUpcoming` that takes a single address. The live invite path uses `SendUpdatedOrganizationInviteEmailsAsync`.
- **Fifteen of the 82 old HTML templates are already MJML output.** The old path can render MJML-built templates; what makes it "old" is the one big class, not the template language.
- **Subjects are English strings in the C# code.** The mail code (`src/Core/Platform/Mail`, `src/Core/MailTemplates`, `src/Libraries/MailDelivery`) has no localization step.

<!-- chapter: Delivery: which provider, and what failure looks like -->

Both paths end with `IMailDeliveryService.SendEmailAsync(message)`. The code behind it is a library of its own, `src/Libraries/MailDelivery`, moved out of `Core` on 2 November 2026.

## The choice

```code lang=csharp file="src/Libraries/MailDelivery/MailDeliveryServiceCollectionExtensions.cs, lines 96 to 117" hl=5-6,11,16,21
@note line=1: This method runs once. The framework calls it the first time something asks for the delivery service and keeps the result.
@note line=5: `string.IsNullOrWhiteSpace(x)` is true for null, empty or blank.
    private static IMailDeliveryService ResolveMailDeliveryService(IServiceProvider serviceProvider)
    {
        var options = serviceProvider.GetRequiredService<IOptions<MailDeliveryOptions>>().Value;

        var awsConfigured = !string.IsNullOrWhiteSpace(options.Amazon.AccessKeySecret);
        if (awsConfigured && !string.IsNullOrWhiteSpace(options.SendGridApiKey))
        {
            return serviceProvider.GetRequiredService<MultiServiceMailDeliveryService>();
        }

        if (awsConfigured)
        {
            return serviceProvider.GetRequiredService<AmazonSesMailDeliveryService>();
        }

        if (!string.IsNullOrWhiteSpace(options.Smtp.Host))
        {
            return serviceProvider.GetRequiredService<MailKitSmtpMailDeliveryService>();
        }

        return serviceProvider.GetRequiredService<NoopMailDeliveryService>();
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/MailDelivery/MailDeliveryServiceCollectionExtensions.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/MailDelivery/MailDeliveryServiceCollectionExtensions.cs#L96-L117)

```diagram title="Which delivery service a server gets"
flowchart TD
  A{"Amazon SES secret set?"} -->|"yes"| B{"SendGrid key set too?"}
  B -->|"yes"| M["Both: each message goes to<br/>SendGrid or SES, by a percentage.<br/>No percentage set: all to SES"]
  B -->|"no"| S["Amazon SES"]
  A -->|"no"| C{"SMTP host set?"}
  C -->|"yes"| T["SMTP"]
  C -->|"no"| N["None: every message is dropped"]
```

| Where | What is configured | What it gets |
|---|---|---|
| Bitwarden's cloud | Amazon and SendGrid keys (INFERENCE: the cloud's real settings are not in the repo) | SES, or SES with a share sent to SendGrid. If `sendGridPercentage` is not set, all of it goes to SES. A failure on one provider is not retried on the other. |
| A self-hosted server | An SMTP host, written by the operator | SMTP |
| A developer's machine | `smtp.host = localhost`, from a committed settings file | SMTP, to MailCatcher |
| Anything with no mail keys | Nothing | The no-op service |

**Four details that explain surprises (FACT):**

- **SendGrid alone is never used.** With a SendGrid key and no Amazon secret, the code falls through to SMTP or nothing. A test asserts this.
- **Placeholder values count as "not set".** The shipped settings contain values such as `"SECRET"`, and the self-hosted installer writes `REPLACE`. Both are turned into "no value" before the choice is made.
- **So an installed server whose operator never filled in SMTP sends nothing, and says nothing (INFERENCE).** It gets the no-op service, which accepts every message and drops it.
- **The setting named `replyToEmail` is the From address.** Every message is sent from `"<site name>" <replyToEmail>`. A message has no From field of its own.

## Failure

```code lang=csharp file="src/Libraries/MailDelivery/AmazonSesMailDeliveryService.cs, lines 127 to 145" hl=6,8,14-15
@note line=1: `MaxSendAttempts` is 2.
@note line=6: Success ends the method.
@note line=8: `catch ... when (condition)` catches only if the condition holds. Here: every attempt except the last.
@note line=12: The last attempt lands here.
@note line=18: `RetryDelayMilliseconds` is 2000.
        for (var attempt = 1; attempt <= MaxSendAttempts; attempt++)
        {
            try
            {
                await _client.SendEmailAsync(request);
                return;
            }
            catch (Exception e) when (attempt < MaxSendAttempts)
            {
                _logger.LogWarning(e, "Failed to send email. Retrying...");
            }
            catch (Exception e)
            {
                throw new MailDeliveryException(
                    $"Amazon SES failed to send the email after {MaxSendAttempts} attempts.", e);
            }

            await Task.Delay(RetryDelayMilliseconds);
        }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/MailDelivery/AmazonSesMailDeliveryService.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/MailDelivery/AmazonSesMailDeliveryService.cs#L127-L145)

- **All three real providers use this same loop (FACT).** SES, SendGrid and SMTP: two attempts, two seconds apart.
- **Because most mail is sent inside a request, a mail failure is a request failure (INFERENCE).** Example: the new-device email is sent during login, and nothing between the login code and the delivery service catches the exception.
- **This loop is recent (FACT, git log).** Until a fix on 30 November 2026 (pull request 9008), a retry that succeeded still raised the error, SendGrid reported success when both attempts failed, and SMTP did not retry at all.

<!-- chapter: The queue, in the cloud only -->

Some emails go to many people at once. Sending hundreds of them inside one web request would be slow, so the old path can put them on a queue.

- **The queue is an Azure Storage queue named `mail` (FACT).**
- **It is used only when the server is not self-hosted and a connection string for it is set (FACT).** Otherwise the "enqueue" call sends the email at once.
- **Seven methods of the old mail service use it (FACT).** Six of them go to many people at once: organization invitations (two methods, an older and an updated one), invitation reminders, claimed-domain notices, offers of a free Families plan paid for by an employer, and security task notices. The seventh, the organization confirmation, queues a single email. One of the seven (the older invitation method) has no caller.
- **The queue holds the data, not the finished email (FACT).** A queue message carries the template name and the model. Rendering happens after it is taken off the queue.
- **The Admin application takes messages off (FACT).** A background loop reads the queue, sleeps 15 seconds when it is empty, and calls the mail service for each message.
- **A queued email that fails is not tried again, and it takes the rest of its batch with it (FACT).** One queue message holds a batch of emails. If one of them fails, the emails after it in that batch are never tried. The loop logs the error and then deletes the whole queue message, whether or not sending worked. The code carries the comment `// TODO: retries?`.
- **The new `Mailer` never uses the queue (FACT).**

```code lang=csharp file="src/SharedWeb/Utilities/ServiceCollectionExtensions.cs, lines 345 to 352" hl=1
@note line=3: `AddSingleton<Interface, Class>()` tells the framework: whenever code asks for this interface, give it one shared instance of this class.
@note line=7: "Blocking" means: do it now, in the caller.
        if (!globalSettings.SelfHosted && CoreHelpers.SettingHasValue(globalSettings.Mail.ConnectionString))
        {
            services.AddSingleton<IMailEnqueuingService, AzureQueueMailService>();
        }
        else
        {
            services.AddSingleton<IMailEnqueuingService, BlockingMailEnqueuingService>();
        }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs#L345-L352)

**Mail that no request asked for (FACT).** Scheduled jobs also send email. Examples: the Admin app sends invitation reminders on weekdays, and the Api app checks every hour for emergency access requests that need a reminder.

<!-- chapter: On your machine, and self-hosted -->

## On a developer's machine

The local setup starts **MailCatcher**, a program that accepts any email and keeps it for you to read. It never forwards anything.

| What | Where |
|---|---|
| Read the caught mail | `http://localhost:1080` |
| The server sends to | `localhost`, port `10250` |
| Started by | the `AppHost` project (which starts the whole server on a development machine, using Microsoft's .NET Aspire), or Docker Compose with the `mail` profile |

The server needs no secret for this. The setting is committed:

```code lang=json file="src/Api/appsettings.Development.json, lines 19 to 24"
    "mail": {
      "smtp": {
        "host": "localhost",
        "port": 10250
      }
    },
```

- **The same block is in the development settings of all six applications that send mail (FACT).**
- **With that host set and no Amazon secret, the delivery choice lands on SMTP (INFERENCE from the code above).**
- **If MailCatcher is not running, sending fails after two attempts (INFERENCE).** For a flow such as login from a new device, that means the request fails. Start MailCatcher before you test flows that send mail.
- **The docs name MailCatcher, not Mailpit or anything else (FACT).** The server setup guide: "catches any outbound email and prevents it from being sent to real email addresses."

## Self-hosted

- **The installer writes SMTP settings with placeholders (FACT).** `globalSettings__mail__smtp__host=REPLACE`, port 587, and a From address of `no-reply@<your domain>`. The operator must fill in the host and usually a username and password.
- **SMTP can also log in with OAuth 2.0 (FACT).** Added on 1 December 2026 (pull requests [8852](https://github.com/bitwarden/server/pull/8852) and [8851](https://github.com/bitwarden/server/pull/8851)), with the client-credentials flow, for Microsoft 365 and for a custom provider, as an alternative to a password.
- **All mail is sent at once (FACT).** No queue exists on a self-hosted server, so the request or scheduled job that asked for an email also sends it.
- **An operator can replace a template with a file on disk (FACT).** The folder is `/etc/bitwarden/mail-templates`. On the old mail service only the HTML part can be replaced: the code looks for a name ending `.txt`, and the text templates are named `.text`. The newer renderer accepts both parts. The README limits this to customers working with Bitwarden support and promises no compatibility between releases.

<!-- chapter: Who owns what -->

Read from the server's `CODEOWNERS` file. On GitHub, the last matching rule wins. (FACT for the rules; the "resulting owner" column is INFERENCE from applying them.)

| What | Where | Owner |
|---|---|---|
| The `Mailer`, the renderer, the old mail service, the code that puts mail on the queue | `src/Core/Platform/Mail` | Platform. The general queue class it builds on, `src/Core/Services/Implementations/AzureQueueService.cs`, matches no rule. |
| The delivery library and its tests | `src/Libraries/MailDelivery` | Platform, except its `packages.lock.json`, which a later rule leaves without an owner |
| The MJML build script and shared MJML components | `src/Core/MailTemplates/Mjml` | UI Foundation, except `.mjmlconfig`, which a later rule leaves without an owner |
| One team's emails: mail classes, templates, MJML sources | that team's folders, for example anything under a folder named `Auth` | That team |
| Old templates in a team folder | `MailTemplates/Handlebars/Auth`, `/AdminConsole`, `/Billing`, and `Handlebars/MJML/Auth` (the welcome emails) | That team |
| Old templates with no team folder, and the shared layouts | the root of `MailTemplates/Handlebars`, `Layouts`, `Provider`, `FamiliesForEnterprise` | No rule matches |
| The loop that reads the queue | `src/Admin/HostedServices` | No rule matches |
| The self-hosted installer's mail settings | `util/Setup` | `dept-shot` and Platform together |

**In one sentence:** Platform owns how mail is rendered, queued and delivered; UI Foundation owns the MJML tooling; every email belongs to a feature team, except a set of old templates that no rule matches.

The rule that gives Platform the rendering code is a name pattern: any path containing `Platform`. The delivery library's path has no such word, and it has an explicit rule of its own.

<!-- chapter: Docs, gaps and commits -->

## Where to read more

- **How to write an email with the `Mailer`.** The README in the code: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Platform/Mail/README.md)
- **How to build MJML.** [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/MailTemplates/Mjml/README.md)
- **MailCatcher in local setup.** The server setup guide: [whole file](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/server/guide.md)

**The contributing docs do not explain how to add an email (FACT).** A search of the docs for `IMailer`, `IMailService`, `mjml` and `.hbs` finds only an illustration in one architecture decision record. The two READMEs above are the guidance.

## Where the docs and the code disagree

| The docs say | The code says |
|---|---|
| Put the built `.html.hbs` "in a directory in `/src/Core/MailTemplates/Mjml`" (both READMEs, in places) | The renderer needs it next to the view class, and that is where all 21 committed files are. The Mailer README also says this, further down. |
| `using Bit.Core.Platform.Mailer;` (Mailer README samples) | The namespace is `Bit.Core.Platform.Mail.Mailer` |
| `public override string Subject => "...";` (Mailer README samples) | `Subject` is declared with a getter and a setter. Real mail classes write `{ get; set; } = "..."`. (INFERENCE: the sample would not compile.) |
| Set a category with `public string? Category => "marketing";` (Mailer README) | `Category` on the base class cannot be overridden, and `Mailer` reads the base one. (INFERENCE: it is always empty for new-path mail.) |
| Text templates are named `*.txt.hbs` (two READMEs) | The code looks for `.text.hbs` |
| `npm run build` generates the HTML templates (templates README) | `build` writes `.html`. Only `build:hbs` and `build:minify` write `.html.hbs`. |
## Not checked

- **Nothing was run.** No email was sent, no MJML was built, no server was started.
- **The cloud's real mail settings.** Which providers it uses and what share goes to SendGrid.
- **The six files that implement SMTP OAuth,** beyond their options and error messages.
- **Every method of the old mail service.** Only the ones cited were read in full.
- **Whether every scheduled job that could send mail was found.** One PAM job was not traced.
- **GitHub's matching rules for `CODEOWNERS`** (case, wildcards) were taken from GitHub's documentation, which says paths are case-sensitive. They were not tested against GitHub itself.

## Commits read

| Repo | Commit | Date |
|---|---|---|
| `bitwarden/server` | `98d3ed2bd` | 11 Dec 2026 |
| `bitwarden/contributing-docs` | `07fbe90` | 11 Dec 2026 |
