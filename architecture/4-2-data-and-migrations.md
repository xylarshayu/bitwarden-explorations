---
title: "The server: data access and migrations"
objective: How the server reads and writes its database in two different ways, why one schema change touches sixteen files, and what keeps an old server working against a new schema.
status: read from code, not run
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
---

<!-- chapter: Start here -->

The server keeps its data in a relational database. It has **two complete sets of code** for talking to that database, and one setting picks which set runs.

**The short version:**

- **Two data access paths, one interface (FACT).** Code that needs data asks an interface such as `IFolderRepository`. Behind it sits one of two classes with the same name. One uses **Dapper** and calls **stored procedures** on SQL Server. The other uses **Entity Framework Core** (EF Core) and builds SQL from C# for PostgreSQL, MySQL, MariaDB and SQLite.
- **The choice is made once, at startup (FACT).** The setting `globalSettings:databaseProvider` decides. Empty means SQL Server.
- **On SQL Server the logic lives in SQL (FACT).** The C# method is a few lines that name a procedure. The repo holds 635 stored procedures. A procedure often does more than its name says.
- **Every feature is written twice (FACT).** There are 60 repository classes on each side. A change in behaviour on one side that is not mirrored on the other compiles and passes the unit tests. A new method is different: both classes fill in the same interface, so it must be added to both or the build fails.
- **The SQL Server schema is described twice as well (FACT).** `src/Sql` holds the schema as it should be. `util/Migrator/DbScripts` holds the 582 dated scripts that actually run. CI fails when the two disagree.
- **One schema change can be sixteen files (FACT, one example).** The newest schema change in the repo touched 16 database files: 7 written by hand and 9 generated, 3 for each of three engines. This page walks through it.
- **The rule for schema changes (FACT, docs).** "The database schema **must** support the previous release of the server." The same docs say there is no automated test suite for it.
- **Bitwarden's cloud runs on SQL Server (FACT, docs; that it is the only engine there is INFERENCE).** The EF Core path serves self-hosted installs (INFERENCE from the docs and the CI setup, which name self-hosted EF deployments such as Bitwarden lite).

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means my reading of those facts, or the documented behaviour of a library whose code was not read. Treat it as a reasoned guess.
```

```callout tone=decision title="If you only work on the clients"
The stepper in the next chapter is enough. The one idea to take from this page: a server feature that touches the database is slow to change, because it is written for two data access paths and migrated on four engines.
```

**Words used on this page:**

- **Repository**: a class whose only job is to read and write one kind of row. `FolderRepository` reads and writes folders.
- **Stored procedure**: a named function that is saved inside the database and written in SQL. The server calls it by name.
- **View**: a saved `SELECT` that can be queried like a table.
- **Migration**: a script that changes an existing database from one schema to the next.
- **Dapper**: a small C# library. You give it SQL text or a procedure name, it runs it and copies each row into an object.
- **EF Core**: Microsoft's object-relational mapper for C#. You write queries in C# and it writes the SQL. The closest TypeScript relatives are TypeORM and Prisma.

**The other server pages:** [The server map](4-0-server-map.md) · [Life of one request](4-1-request-life.md) · [Push and live notifications](4-3-push-and-notifications.md) · [Config and feature flags](4-4-config-and-flags.md) · [Mail](4-5-mail.md) · [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md)

<!-- chapter: One read, two paths -->

The example is the smallest real one: **read all folders that belong to one user**. Step through it once, then flip the **SQL Server** switch off and step through it again. The first two boxes stay. Everything after them changes.

```stepper figure=figures/4-two-paths.svg title="One read, two paths"
switch: SQL Server
code: caller Server src/Api/Vault/Controllers/FoldersController.cs | GetAll, line 56
code: interface Server src/Core/Vault/Repositories/IFolderRepository.cs | the interface, 26 lines
code: e-impl Server src/SharedWeb/Utilities/ServiceCollectionExtensions.cs | AddDatabaseRepositories, line 94
code: dapper Server src/Infrastructure.Dapper/Vault/Repositories/FolderRepository.cs | GetManyByUserIdAsync, line 37
code: ef Server src/Infrastructure.EntityFramework/Vault/Repositories/FolderRepository.cs | GetManyByUserIdAsync, line 34
code: context Server src/Infrastructure.EntityFramework/Repositories/DatabaseContext.cs | one property per table
code: view Server src/Sql/dbo/Vault/Views/FolderView.sql | six lines
code: table Server src/Sql/dbo/Vault/Tables/Folder.sql | the table on SQL Server
code: table-ef Server src/Infrastructure.EntityFramework/Vault/Models/Folder.cs | the class EF Core maps to the table

# A caller asks for a user's folders
parts: caller e-ask interface
key: The caller knows only the interface. Nothing above this line knows which database is in use.
changed: Nothing yet. The call is waiting on the interface.

The caller here is the controller action behind `GET /folders`. It calls `GetManyByUserIdAsync(userId)` on an `IFolderRepository`.

The same method is called from five other places under `src`, for example the sync endpoint, and from one in the database seeder under `util/Seeder`. All of them hold the interface, never a concrete class.

# Startup chose the Dapper class
needs: switch
parts: e-impl dapper
key: One `if` at startup registers the Dapper classes or the EF Core classes. It never registers both sets.
changed: The call lands in `FolderRepository` from `src/Infrastructure.Dapper`.

When the process started, `AddDatabaseRepositories` read the setting `globalSettings:databaseProvider`. It was empty or `sqlserver`, so the Dapper classes were registered.

# Startup chose the EF Core class
off: Startup chose the Dapper class
parts: e-impl ef
key: The setting named another engine, so the class with the same name from the other project was registered.
changed: The call lands in `FolderRepository` from `src/Infrastructure.EntityFramework`.

The setting was `postgres`, `postgresql`, `mysql`, `mariadb` or `sqlite`. The two classes share a name and an interface, and nothing else.

# Dapper calls a stored procedure by name
needs: switch
parts: e-call procedure engine-sql
key: The C# sends a procedure name and one parameter. It contains no SQL.
changed: SQL Server is running `[dbo].[Folder_ReadByUserId]` with `@UserId`.

The method opens a connection and asks Dapper to run the procedure. The procedure is stored inside SQL Server. A migration script put it there.

# A C# query goes to DatabaseContext
off: Dapper calls a stored procedure by name
parts: e-ctx context
key: The query is written in C#, against a property of `DatabaseContext`. No procedure is involved.
changed: EF Core holds a query: folders where `UserId` equals the given id.

`DatabaseContext` is EF Core's picture of the database. It has one `DbSet` property per table or view it knows, 80 in all. `dbContext.Folders` stands for the `Folder` table.

# The procedure reads the table through a view
needs: switch
parts: e-read view table
key: Read procedures select from a view, and the view selects from the table.
changed: The matching rows are read.

`Folder_ReadByUserId` runs `SELECT * FROM [dbo].[FolderView] WHERE [UserId] = @UserId`. `FolderView` is `SELECT * FROM [dbo].[Folder]`. Here the view adds nothing. For other tables the view is where joins and computed columns live.

# EF Core sends plain SQL to the table
off: The procedure reads the table through a view
parts: e-sql table-ef engine-ef
key: EF Core turns the C# query into a `SELECT` in the dialect of the configured engine and sends it.
changed: The matching rows are read.

The table has the same name, `Folder`. It was created by an EF Core migration, not by the SQL Server scripts. (INFERENCE: the SQL text itself is produced inside EF Core and was not captured for this page.)

# Either way, the caller gets the same kind of object
parts: interface caller
key: Both classes return a collection of `Bit.Core.Vault.Entities.Folder`. The caller cannot tell which path ran.
changed: The caller has its folders.

Dapper copies each row's columns into a `Folder` by matching names. EF Core fills its own `Folder` model class first, then a library called AutoMapper copies that into the Core `Folder`.
```

**What the figure leaves out (FACT):**

- **EF Core is set up even on SQL Server.** `AddDatabaseRepositories` calls `SetupEntityFramework` before the `if`. Some repositories exist only as EF Core classes, so a SQL Server deployment uses EF Core for them. Most Secrets Manager repositories are an example: secrets, projects, service accounts and access policies, all in the licensed code under `bitwarden_license`.
- **MariaDB is treated as MySQL.** The setting value `mariadb` selects the MySQL provider.
- **An unknown setting value falls back silently.** The `switch` has an empty `default` branch, so a misspelt value leaves the provider as SQL Server with an empty connection string.

<!-- chapter: Reading the two repositories -->

Here is the same method twice. Read them side by side once and you can read any repository in the codebase.

## The interface both classes implement

`IFolderRepository` extends a generic base interface that gives every repository the same five methods.

```code lang=csharp file="src/Libraries/Data/Repositories/IRepository.cs, lines 7 to 14"
@note line=1: `where T : class, ...` is a constraint on the type parameter, like `T extends ...` in TypeScript.
@note line=3: `Task<T?>` is `Promise<T | null>`.
public interface IRepository<T, TId> where TId : IEquatable<TId> where T : class, ITableObject<TId>
{
    Task<T?> GetByIdAsync(TId id);
    Task<T> CreateAsync(T obj);
    Task ReplaceAsync(T obj);
    Task UpsertAsync(T obj);
    Task DeleteAsync(T obj);
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/Data/Repositories/IRepository.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/Data/Repositories/IRepository.cs#L7-L14)

`IFolderRepository` adds four folder-specific methods, among them `GetManyByUserIdAsync`. [Open the file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Repositories/IFolderRepository.cs)

## The Dapper version

```code lang=csharp file="src/Infrastructure.Dapper/Vault/Repositories/FolderRepository.cs, lines 37 to 48" hl=5-8
@note line=3: `using (...) { }` closes the connection when the block ends, like `try { } finally { connection.close() }`.
@note line=6: `$"..."` is a template string. `{Schema}` is `dbo`, so this is the text `[dbo].[Folder_ReadByUserId]`.
@note line=7: `new { UserId = userId }` is an object literal. Dapper turns each property into a procedure parameter with the same name.
public async Task<ICollection<Folder>> GetManyByUserIdAsync(Guid userId)
{
    using (var connection = new SqlConnection(ConnectionString))
    {
        var results = await connection.QueryAsync<Folder>(
            $"[{Schema}].[Folder_ReadByUserId]",
            new { UserId = userId },
            commandType: CommandType.StoredProcedure);

        return results.ToList();
    }
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.Dapper/Vault/Repositories/FolderRepository.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.Dapper/Vault/Repositories/FolderRepository.cs#L37-L48)

The SQL it names is in a different file, in a different language:

```code lang=sql file="src/Sql/dbo/Vault/Stored Procedures/Folder/Folder_ReadByUserId.sql, lines 1 to 13"
@note line=2: The parameter. Its name matches the property name in the C# object literal.
@note line=10: Reads from the view, not from the table.
CREATE PROCEDURE [dbo].[Folder_ReadByUserId]
    @UserId UNIQUEIDENTIFIER
AS
BEGIN
    SET NOCOUNT ON

    SELECT
        *
    FROM
        [dbo].[FolderView]
    WHERE
        [UserId] = @UserId
END
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Sql/dbo/Vault/Stored%20Procedures/Folder/Folder_ReadByUserId.sql) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Sql/dbo/Vault/Stored%20Procedures/Folder/Folder_ReadByUserId.sql#L1-L13)

## The EF Core version

```code lang=csharp file="src/Infrastructure.EntityFramework/Vault/Repositories/FolderRepository.cs, lines 34 to 45" hl=6-8
@note line=1: The return type is spelled out in full because this file has its own class named `Folder` (the EF Core model).
@note line=6: This is LINQ query syntax: SQL-shaped C#. It builds a query object. Nothing runs yet.
@note line=9: `ToListAsync()` is the line that sends SQL to the database.
@note line=10: AutoMapper copies the EF Core model objects into Core `Folder` objects.
public async Task<ICollection<Core.Vault.Entities.Folder>> GetManyByUserIdAsync(Guid userId)
{
    using (var scope = ServiceScopeFactory.CreateScope())
    {
        var dbContext = GetDatabaseContext(scope);
        var query = from f in dbContext.Folders
                    where f.UserId == userId
                    select f;
        var folders = await query.ToListAsync();
        return Mapper.Map<List<Core.Vault.Entities.Folder>>(folders);
    }
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.EntityFramework/Vault/Repositories/FolderRepository.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.EntityFramework/Vault/Repositories/FolderRepository.cs#L34-L45)

```callout tone=info title="C# note: LINQ"
`from f in dbContext.Folders where f.UserId == userId select f` reads like SQL but it is C#. The compiler turns it into method calls, the same as `dbContext.Folders.Where(f => f.UserId == userId)`. You will see both spellings. On a `DbSet` the lambda is not run in memory: EF Core reads the expression and translates it into SQL. (INFERENCE: this is EF Core's documented behaviour. Its code was not read.)

The page [Life of one request](4-1-request-life.md) has a full table of C# next to TypeScript.
```

## Where the procedure names come from

The five basic methods are not written per repository on the Dapper side. A generic base class builds the procedure name from the type name.

```code lang=csharp file="src/Infrastructure.Dapper/Repositories/Repository.cs, lines 30 to 44" hl=2,9
@note line=2: `typeof(T).Name` is the class name as a string at run time. For `Repository<Folder, Guid>` it is `"Folder"`. C# keeps generic types at run time. TypeScript erases them.
@note line=9: So `GetByIdAsync` on a folder repository calls `[dbo].[Folder_ReadById]`.
    protected string Schema { get; private set; } = "dbo";
    protected string Table { get; private set; } = typeof(T).Name;

    public virtual async Task<T?> GetByIdAsync(TId id)
    {
        using (var connection = new SqlConnection(ConnectionString))
        {
            var results = await connection.QueryAsync<T>(
                $"[{Schema}].[{Table}_ReadById]",
                new { Id = id },
                commandType: CommandType.StoredProcedure);

            return results.SingleOrDefault();
        }
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.Dapper/Repositories/Repository.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.Dapper/Repositories/Repository.cs#L30-L44)

**The naming pattern (FACT):** `<Table>_ReadById`, `<Table>_Create`, `<Table>_Update` and `<Table>_DeleteById`. To find the SQL behind a Dapper call, search `src/Sql/dbo` for a file with the procedure's name.

## The line that picks a path

```code lang=csharp file="src/SharedWeb/Utilities/ServiceCollectionExtensions.cs, lines 94 to 106" hl=6-13
@note line=1: `this IServiceCollection services` makes this an extension method. Callers write `services.AddDatabaseRepositories(...)` as if the method belonged to `services`.
@note line=3: Returns two values at once (a tuple) and unpacks them, like `const [provider, connectionString] = ...`.
@note line=4: EF Core is always set up, before the choice.
    public static SupportedDatabaseProviders AddDatabaseRepositories(this IServiceCollection services, GlobalSettings globalSettings)
    {
        var (provider, connectionString) = GetDatabaseProvider(globalSettings);
        services.SetupEntityFramework(connectionString, provider);

        if (provider != SupportedDatabaseProviders.SqlServer)
        {
            services.AddPasswordManagerEFRepositories(globalSettings.SelfHosted);
        }
        else
        {
            services.AddDapperRepositories(globalSettings.SelfHosted);
        }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs#L94-L106)

Ten projects call this method at startup, among them Api, Identity, Admin, Events and Billing (FACT).

## A procedure can do more than its name says

This is the part that differs most from code written against an ORM.

- **`Folder_Create` also touches the user row (FACT).** After the `INSERT`, its last statement is `EXEC [dbo].[User_BumpAccountRevisionDate] @UserId`. That date is what tells a user's other devices that something changed.
- **`Folder_DeleteById` is 64 lines (FACT).** It first removes the folder from every vault item that was filed in it, then deletes the row, then bumps the same date.
- **The EF Core class has to repeat that in C# (FACT).** The EF Core `FolderRepository` overrides `DeleteAsync` to go through its `DeleteManyAsync`, which unfiles the items, removes the rows and calls a C# helper, `UserBumpAccountRevisionDateAsync`. The helper file, `DatabaseContextExtensions.cs`, holds the C# twins of several such procedures.
- **Nothing forces the two to match (INFERENCE).** The EF Core `FolderRepository` does not override `CreateAsync`, and the generic base version only inserts the row. Whether the date is bumped somewhere else on that path was not traced, so this is not a claim that there is a bug. It shows where a difference between the two paths would hide.

```callout tone=warning title="When you read server code for a side effect"
If a service method looks too short to explain what you saw happen, open the stored procedure. On SQL Server, 88 `.sql` files under `src/Sql/dbo` mention `BumpAccountRevisionDate`.
```

**The size of the doubled code (FACT, counted with `find` and `grep`):**

| What | Count |
|---|---|
| Repository classes, Dapper side | 60 |
| Repository classes, EF Core side | 60 |
| Stored procedures in `src/Sql/dbo` | 635 |
| Tables | 72 |
| Views | 71 |
| EF Core model files | 72 |

<!-- chapter: Two descriptions of one schema -->

For SQL Server, the repo describes the schema **twice**, in two folders, and both must be edited for every change.

```diagram title="Two folders, one schema, and the check between them"
flowchart LR
  A["src/Sql/dbo<br/>786 .sql files<br/>the schema as it should be now"] -->|"build"| D["a schema package<br/>(DACPAC)"]
  B["util/Migrator/DbScripts<br/>582 dated scripts<br/>every change, in order"] -->|"run all of them on an empty SQL Server"| E["a real database"]
  D --> C{"compare"}
  E --> C
  C -->|"they differ"| F["CI fails"]
  C -->|"identical"| G["CI passes"]
```

- **`src/Sql/dbo` is the schema as it should be now (FACT).** One file per table, view, procedure and function, each a plain `CREATE` statement. This is where you read what a table looks like today. Nothing in the repo deploys these files to a database: CI only builds them into a package to compare against.
- **`util/Migrator/DbScripts` is the list of changes (FACT).** Each file takes a database from the state before it to the state after it. These are the scripts that run. The oldest is `2017-08-19_00_InitialSetup.sql`.
- **CI compares the two (FACT).** A job in `test-database.yml` builds `src/Sql` into a package, runs every script in `DbScripts` on an empty SQL Server, and asks Microsoft's `sqlpackage` tool for the difference. Any difference, apart from column order and comments, fails with "Migration files are not in sync with the SQL project".
- **Why keep both (docs, FACT):** `mssql.md` calls the definitions in `src/Sql` a "master" reference "for the intended and final state of the database at that time". (INFERENCE: nobody can learn a table's current shape by reading 582 scripts in order, so the first folder exists for reading and the second for running.)

**How a migration script is found and run (FACT):**

- **A library called DbUp runs the scripts.** The scripts are compiled into the `Migrator` library as embedded files.
- **A table remembers what has run.** DbUp records each applied script in the table `[dbo].[Migration]`, so a script runs once per database. The exception is the "repeatable" mode, which records nothing: the self-hosted `setup` program uses it to run the `DbScripts_transition` folder after the ordinary scripts. (INFERENCE from DbUp's documented behaviour: scripts run in name order. That is why the names start with a date.)
- **File names are checked.** A new script must match `YYYY-MM-DD_NN_Description.sql` and must sort after the newest existing script. `dev/verify_migrations.ps1` enforces both in CI.
- **A merged script may not be edited.** A pull request that modifies an existing file in `DbScripts` gets the label `DB-migrations-changed`, and a second workflow fails a check on any pull request with that label, with the message "PRs with the 'DB-migrations-changed' label cannot be merged". (Whether that check is required for merging is a repository setting, not visible in the code.)

```filetree
. util/Migrator/
.   DbMigrator.cs -- sets up DbUp: which folder, which journal table, retries
.   SqlServerDbMigrator.cs -- the small class the Admin app calls on self-hosted installs
.   MigratorConstants.cs -- the journal table name and the folder names
.   DbScripts/ -- 582 scripts, flat, one per change
.     2017-08-19_00_InitialSetup.sql -- the oldest
.     2026-12-11_00_AddSendCipherIdIndex.sql -- the newest, used in the next chapter
.   DbScripts_transition/ -- only a placeholder file today; see the chapter on the compatibility rule
.   DbScripts_finalization/ -- only a placeholder file today
```

## The other engines have a third description

PostgreSQL, MySQL and SQLite do not use any of the above. EF Core has its own migration system.

- **The schema comes from C# classes (FACT).** EF Core model classes and `*Configuration.cs` files under `src/Infrastructure.EntityFramework` describe tables and indexes.
- **A tool writes the migrations (FACT).** `dev/ef_migrate.ps1 <Name>` runs `dotnet ef migrations add` three times, once each for MySQL, PostgreSQL and SQLite. Each run compares the C# model with a stored snapshot and writes a migration class.
- **Each engine has its own project (FACT).** `util/MySqlMigrations` and `util/PostgresMigrations` hold 184 migration classes each. `util/SqliteMigrations` holds 162. MariaDB uses the MySQL ones. The `[Migration]` attribute EF Core uses to find a migration sits in the generated `.Designer.cs` file beside each class. In each project one class, `..._AddUseOrganizationDomainsData.cs`, has no Designer file and so no attribute, which leaves 183 and 161 carrying it.
- **CI checks that none is missing (FACT).** `dotnet ef migrations has-pending-model-changes` fails the build if the C# model changed and no migration was added. The script `dev/verify_migrations.ps1` also checks the file names and their order for all three engines.

<!-- chapter: One change, sixteen files -->

The newest schema change in the repo is commit `98d3ed2bd` (11 Dec 2026). It is a small feature: when a vault item is deleted, a Send that shared that item must be cleaned up later by a background job. (A **Send** is Bitwarden's feature for sharing one thing through a link.) The job needs one new query and one new index.

The commit changed 29 files. **Sixteen of them are database files.** Here they are.

```filetree
. src/Core/Tools/Repositories/
~   ISendRepository.cs -- 1. the new method on the interface
. src/Infrastructure.Dapper/Tools/Repositories/
~   SendRepository.cs -- 2. SQL Server: call the new procedure
. src/Sql/dbo/Tools/
+   Stored Procedures/Send_ReadItemSendsWithDeletedCipher.sql -- 3. the new procedure, as it should be
~   Tables/Send.sql -- 4. the table, as it should be: one constraint gone, one index added
. util/Migrator/DbScripts/
+   2026-12-11_00_AddSendCipherIdIndex.sql -- 5. the script that changes an existing SQL Server database
. src/Infrastructure.EntityFramework/Tools/
~   Repositories/SendRepository.cs -- 6. other engines: the same query, written in C#
~   Configurations/SendEntityTypeConfiguration.cs -- 7. other engines: declare the index on the C# model
. util/MySqlMigrations/Migrations/
+   20261211183858_AddSendCipherIdIndex.cs -- generated: create the index on MySQL and MariaDB
+   20261211183858_AddSendCipherIdIndex.Designer.cs -- generated: 4,744 lines, the whole model at this point
~   DatabaseContextModelSnapshot.cs -- generated: the snapshot the next migration is compared with
. util/PostgresMigrations/Migrations/
+   20261211183852_AddSendCipherIdIndex.cs -- generated, as above, for PostgreSQL
+   20261211183852_AddSendCipherIdIndex.Designer.cs -- generated, 4,750 lines
~   DatabaseContextModelSnapshot.cs -- generated
. util/SqliteMigrations/Migrations/
+   20261211183846_AddSendCipherIdIndex.cs -- generated, as above, for SQLite
+   20261211183846_AddSendCipherIdIndex.Designer.cs -- generated, 4,733 lines
~   DatabaseContextModelSnapshot.cs -- generated
```

**How to read that list:**

- **Written by hand: seven files.** The rows numbered 1 to 7. This is the real work.
- **Generated: nine files.** The tool wrote them. About 14,200 of the commit's 14,966 added lines are the three Designer files. When you review such a pull request, skip them.

## The SQL Server script

```code lang=sql file="util/Migrator/DbScripts/2026-12-11_00_AddSendCipherIdIndex.sql, lines 3 to 24" hl=1,12
@note line=1: Only drop the constraint if it is still there. Running the script twice does no harm.
@note line=10: `GO` ends a batch. It is a separator for the tool that runs the script, not SQL.
@note line=12: The same guard for the new index.
IF EXISTS (
    SELECT 1
    FROM sys.foreign_keys
    WHERE object_id = OBJECT_ID('[dbo].[FK_Send_Cipher]')
)
BEGIN
    ALTER TABLE [dbo].[Send]
        DROP CONSTRAINT [FK_Send_Cipher]
END
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE object_id = OBJECT_ID('[dbo].[Send]')
        AND name = 'IX_Send_CipherId'
)
BEGIN
    CREATE NONCLUSTERED INDEX [IX_Send_CipherId]
        ON [dbo].[Send] ([CipherId] ASC)
END
GO
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/util/Migrator/DbScripts/2026-12-11_00_AddSendCipherIdIndex.sql) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/util/Migrator/DbScripts/2026-12-11_00_AddSendCipherIdIndex.sql#L3-L24)

The rest of the script (FACT) creates the procedure with `CREATE OR ALTER PROCEDURE`, which is also safe to run twice, and then fills the `CipherId` column for existing rows with an `UPDATE`.

**The pattern to take away:** in `src/Sql` the statement is a bare `CREATE`. In the migration script the same statement is wrapped in a guard (`IF NOT EXISTS`, `CREATE OR ALTER`). The docs require it: "All database migrations should support being run multiple times."

## The same index, for PostgreSQL

```code lang=csharp file="util/PostgresMigrations/Migrations/20261211183852_AddSendCipherIdIndex.cs, lines 11 to 17"
@note line=1: `Up` applies the change. The file also has a `Down` that drops the index again.
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.CreateIndex(
            name: "IX_Send_CipherId",
            table: "Send",
            column: "CipherId");
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/util/PostgresMigrations/Migrations/20261211183852_AddSendCipherIdIndex.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/util/PostgresMigrations/Migrations/20261211183852_AddSendCipherIdIndex.cs#L11-L17)

Nobody typed this. It was generated from three hand-written lines in `SendEntityTypeConfiguration.cs` that say the model has an index on `CipherId`.

## The same query, twice

On SQL Server the new repository method names the new procedure. On the other engines it is one C# expression:

```code lang=csharp file="src/Infrastructure.EntityFramework/Tools/Repositories/SendRepository.cs, lines 219 to 228" hl=5-7
@note line=6: The whole procedure body as one lambda: item Sends that have a cipher id for which no cipher exists.
    public async Task<ICollection<Core.Tools.Entities.Send>> GetManyItemSendsWithDeletedCipherAsync()
    {
        using var scope = ServiceScopeFactory.CreateScope();
        var dbContext = GetDatabaseContext(scope);
        var results = await dbContext.Sends
            .Where(s => s.Type == SendType.Item && s.CipherId != null && !dbContext.Ciphers.Any(c => c.Id == s.CipherId))
            .ToListAsync();
        // Not decrypted here, matching the Dapper implementation: the caller only deletes these Sends.
        return Mapper.Map<List<Core.Tools.Entities.Send>>(results);
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.EntityFramework/Tools/Repositories/SendRepository.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Infrastructure.EntityFramework/Tools/Repositories/SendRepository.cs#L219-L228)

**Two things this commit shows about keeping the paths equal (FACT):**

- **The two sides are not line-for-line the same change.** The SQL Server script drops a foreign key and fills a column for old rows. The three EF Core migrations only create the index. The foreign key is not in the EF Core model at this commit, so those engines had nothing to drop. The fill has no EF Core counterpart, so on PostgreSQL, MySQL and SQLite an old Send keeps an empty `CipherId` after this migration. Whether other code repairs those rows later was not traced (the commit message speaks of healing the column on edits).
- **The commit added no database integration test.** No file under `test/Infrastructure.IntegrationTest` changed. The new procedure and its C# twin are checked against each other only by the people who reviewed them.

<!-- chapter: Who runs the migrations -->

A migration script does nothing until something runs it. Who does that depends on where the server lives.

| Where | What runs the migrations | Marker |
|---|---|---|
| A developer's machine, SQL Server | `pwsh dev/migrate.ps1`, which runs the small console program `util/MsSqlMigratorUtility` | FACT |
| A developer's machine, other engines | `dev/migrate.ps1 -postgres` (or `-mysql`, `-mariadb`, `-sqlite`), which runs `dotnet ef database update` | FACT |
| A developer's machine, with the Aspire AppHost | One `migrate-<engine>` resource per enabled engine (SQLite only when it is set to external), plus a second one ending in `-selfhost` for SQL Server, runs the same script | FACT |
| Self-hosted, at install or update | The `setup` container (`util/Setup`) runs the SQL Server scripts, then the transition folder, when it is started with `-db` | FACT. What passes `-db` is outside these repos. |
| Self-hosted, every start of the Admin app | A background service, `DatabaseMigrationHostedService`, runs the migrations for whichever engine is configured. It is registered only when the server is self-hosted. | FACT |
| Bitwarden's cloud | Not in these repos. The Migrator README says it is "typically executed during application startup or as part of CI/CD pipelines". `MsSqlMigratorUtility` is built as a container image and as standalone binaries. | INFERENCE: a deploy pipeline runs that utility before new code goes out. |

**Three details that explain odd things you may see (FACT):**

- **The migrator retries.** `DbMigrator` tries up to 9 times, 20 seconds apart, while SQL Server answers that it is in "script upgrade mode". After that it gives up and returns `false` without raising an error. On a self-hosted server, Admin wraps the call in its own loop: 10 attempts, 20 seconds apart, for any database error. So a database that is still starting does not fail the install.
- **Among the web applications, only Admin runs migrations.** A search for migrator calls finds no other application. (INFERENCE: the Api does not check the schema when it starts, so if it runs against an old schema the first sign is a failing procedure call.)
- **The Admin app picks its migrator by engine.** The same four-way choice as the repositories: SQL Server uses DbUp, the other three call EF Core's `Database.Migrate()`.

<!-- chapter: The rule: the old server must still work -->

Bitwarden calls its approach **evolutionary database design**, EDD for short. The whole of it follows from one sentence in the docs:

> "the database schema **must** support the previous release of the server."

**Why (FACT, docs):** in Bitwarden's always-on production environments, the database is migrated first and the new server code is rolled out after it, with no downtime. For a while, old code runs against the new schema. If the rollout goes wrong and the code is rolled back, the schema is not rolled back with it.

**What the rule means for one change (FACT, docs):**

- **A new procedure parameter gets a default.** The docs: "any existing stored procedure accepts the same input parameters and that new parameters have nullable defaults". Old code that does not send the parameter still works.
- **A new column is nullable or has a default.** Old code that does not write the column still works.
- **A rename is done in steps.** The procedures read the new column first and fall back to the old one, and keep writing the old one, until a later release removes it.
- **A script can be run twice.** That is what the guards in the chapter "One change, sixteen files" are for.

**The three phases the docs describe (FACT, docs):**

| Phase | When it runs | What it may do | Folder |
|---|---|---|---|
| Initial | Before the new code is deployed | Add what the new release needs without breaking the current one. Must be quick. | `util/Migrator/DbScripts` |
| Transition | In the background, after the deploy | Move or fill data only. No schema changes. | `util/Migrator/DbScripts_transition` |
| Finalization | With the release after next | Remove what the old code needed. | `util/Migrator/DbScripts_finalization` |

```callout tone=warning title="The three phases on paper, one folder in practice"
**FACT:** the transition and finalization folders hold only a placeholder file today. Git history shows the finalization folder last held a script from 1 Nov 2023 to 12 Feb 2024. The transition folder has held only the placeholder since it was created in October 2023. The folder it replaced, `DbScripts_data_migration`, lost its last script in September 2023.

**FACT, docs:** `edd.mdx` says scripts in these two folders are moved into `DbScripts` after the deploy that runs them, so an empty folder means nothing is waiting. Git history of the two folders shows no script added since November 2023.

**INFERENCE:** since then, changes have gone straight into `DbScripts`, each written to be backwards compatible on its own. The example in the chapter "One change, sixteen files" does that: it fills the column with an `UPDATE` inside the ordinary script.
```

## What CI checks, and what it leaves to you

| Rule | Checked by a machine? |
|---|---|
| `src/Sql` and `DbScripts` describe the same schema | Yes. The `validate` job compares them. |
| A new script has a valid name and sorts last | Yes. `dev/verify_migrations.ps1`. |
| A merged script is never edited | Yes. A label makes a check fail. |
| An EF Core model change has a migration for each engine | Yes. `has-pending-model-changes`, three times. |
| All migrations apply cleanly on SQL Server, PostgreSQL, MySQL, MariaDB and SQLite | Yes. The `test` job migrates all five. |
| The new schema works with the previous server release | **No.** The docs say: "We currently do not have an automated test suite for this and it's up to the developers". |
| A script can be run twice | **No** (INFERENCE: CI runs each script once, on an empty database). |
| New parameters have defaults, new columns are nullable | **No** (INFERENCE: no lint step for it was found). |
| The Dapper class and the EF Core class behave the same | **Only where someone wrote an integration test.** See the next chapter. |

Every "Yes" row but one lives in `test-database.yml`. The rule against editing a merged script is in two other workflows: `protect-files.yml` adds the label and `enforce-labels.yml` fails a check on any pull request that carries it. Open [`test-database.yml`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/workflows/test-database.yml).

<!-- chapter: One test, five databases -->

The CI check that the two data access paths agree is a test project that runs each test against every database.

```code lang=csharp file="test/Infrastructure.IntegrationTest/Vault/Repositories/FolderRepositoryTests.cs, lines 13 to 36" hl=1,16
@note line=1: `[Theory, DatabaseData]` are attributes, like decorators. `DatabaseData` runs this method once per configured database.
@note line=3: The parameters are repository interfaces. The attribute builds them: the Dapper classes for SQL Server, the EF Core classes for the rest.
@note line=16: The call under test. Everything after it reads back through the same interface.
    [Theory, DatabaseData]
    public async Task DeleteManyAsync_DeletesRequestedFolders_AndUnfilesTheirCiphers(
        IUserRepository userRepository,
        IFolderRepository folderRepository,
        ICipherRepository cipherRepository)
    {
        var user = await CreateUserAsync(userRepository);

        var deletedFolder = await CreateFolderAsync(folderRepository, user.Id, "deleted");
        var keptFolder = await CreateFolderAsync(folderRepository, user.Id, "kept");

        var cipherInDeletedFolder = await CreateCipherAsync(cipherRepository, user.Id, deletedFolder.Id);
        var cipherInKeptFolder = await CreateCipherAsync(cipherRepository, user.Id, keptFolder.Id);
        var unfiledCipher = await CreateCipherAsync(cipherRepository, user.Id, null);

        await folderRepository.DeleteManyAsync([deletedFolder.Id], user.Id);

        Assert.Null(await folderRepository.GetByIdAsync(deletedFolder.Id, user.Id));
        Assert.NotNull(await folderRepository.GetByIdAsync(keptFolder.Id, user.Id));

        Assert.Null((await cipherRepository.GetByIdAsync(cipherInDeletedFolder.Id, user.Id)).FolderId);
        Assert.Equal(keptFolder.Id, (await cipherRepository.GetByIdAsync(cipherInKeptFolder.Id, user.Id)).FolderId);
        Assert.Null((await cipherRepository.GetByIdAsync(unfiledCipher.Id, user.Id)).FolderId);
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/test/Infrastructure.IntegrationTest/Vault/Repositories/FolderRepositoryTests.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/test/Infrastructure.IntegrationTest/Vault/Repositories/FolderRepositoryTests.cs#L13-L36)

- **One method, five runs in CI (FACT for the list, INFERENCE that each test becomes five cases).** The workflow configures PostgreSQL, MySQL, SQL Server, SQLite and MariaDB.
- **The test only knows the interface (FACT).** That is the point. The same assertions run through a stored procedure on one engine and through LINQ on the others. If the two disagree, one run fails.
- **Coverage is what people wrote (FACT).** The `DatabaseData` attribute is used 740 times in 80 files, most often written `[DatabaseTheory, DatabaseData]` or `[Theory, DatabaseData]`. There are 60 repository classes per side and 635 procedures, so many methods have no such test.
- **These tests are not the unit tests (FACT).** The ordinary unit tests replace repositories with fakes. They pass even when a procedure and its C# twin disagree.

<!-- chapter: Data that lives elsewhere -->

Not everything is in the relational database. Several kinds of data go to a different store, and **which** store depends on whether the server is Bitwarden's cloud or self-hosted.

| Data | Bitwarden's cloud | Self-hosted |
|---|---|---|
| Vault data, users, organizations | SQL Server (Azure SQL, per the docs) | The engine named in the setting |
| Event log (who did what) | Azure Table Storage | A table in the same database |
| Login grants (refresh tokens and the like) | Azure Cosmos DB, when its connection string is set | A table in the same database |
| Attachments and Send files | Azure Blob Storage | The local disk |
| Mail waiting to be sent | An Azure queue | No queue. Mail is sent inline. |
| Cache | Redis, or memory when Redis is not set | Redis, or a `Cache` table in the same database |

- **Every cloud entry is switched by a setting (FACT).** The code registers the Azure class when the server is not self-hosted, or when a connection string is present.
- **The cloud's real settings are not in the repos (INFERENCE for the whole "cloud" column).** The table says what the code does when those settings are present.
- **Read replicas exist on the Dapper path only (FACT).** Some Dapper repositories open a second connection string, `ReadOnlyConnectionString`, for heavy read queries: 21 places in 8 files. The docs say it points at a read replica of Azure SQL Hyperscale and warn that data consistency between the two is not guaranteed. No EF Core repository reads a read-only connection string.

The page [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md) covers the cloud and self-hosted split for the whole server.

<!-- chapter: Who owns what -->

Ownership here is read from `.github/CODEOWNERS`, the file GitHub uses to ask for reviews (FACT unless marked).

| Path | Owner | What it means |
|---|---|---|
| `src/Sql/**` | `dept-dbops`, except the team folders | The database operations group reviews the shared schema folders: 481 of the 786 files. The other 305 sit in team folders such as `src/Sql/dbo/Vault`, `Tools`, `Auth` and `AdminConsole`, and a later rule gives each of those to its team. The `Folder` and `Send` files used on this page are among them. |
| `util/Migrator/DbScripts*/**` | `dept-dbops` | and every SQL Server migration script |
| `util/MySqlMigrations`, `util/PostgresMigrations`, `util/SqliteMigrations` | `dept-dbops` | and every EF Core migration |
| `util/Migrator/**` (the C# around the scripts) | `team-platform-dev` | The file says: "The Platform team owns the Migrator project code" |
| `util/MsSqlMigratorUtility/**` | `team-platform-dev` | The console program that runs migrations |
| `util/Setup/**` | `dept-shot` and `team-platform-dev` | The self-hosted installer. Its `Dockerfile` and `entrypoint.sh` go to `team-appsec` and `dept-shot` instead. |
| `.github/workflows/test-database.yml` | `team-platform-dev` | The CI checks from the earlier chapter |
| `**/*Platform*` | `team-platform-dev` | Any folder or file with Platform in its name, including `src/Sql/dbo/Platform` |
| `src/Infrastructure.Dapper`, `src/Infrastructure.EntityFramework` | no rule of their own | Team subfolders such as `Vault/` match that team's `**/Vault` rule. The shared files at the root match no rule, and the file has no catch-all rule, so they have no owner. |

**In one sentence:** the Platform team owns the machinery that runs migrations and the CI that checks them. The database operations group owns the content of every migration and the shared schema folders. Each product team owns its own repositories and its own folder of schema files.

```callout tone=info title="Why the team folders win"
GitHub uses the last matching rule in CODEOWNERS. The team rules such as `**/Vault` come after `src/Sql/**` in the file, so they win for `src/Sql/dbo/Vault`. The file itself shows the rule at work: a late line hands `src/Sql/dbo/Pam` back to `dept-dbops`, with the comment "PAM DB schema stays with DBOps, consistent with src/Sql/** above". This is read from the file and GitHub's documented rule. It was not tested on GitHub.
```

<!-- chapter: Docs, gaps and commits -->

## Where to read more

- **Bitwarden's own skill files for this work.** The server repo ships guides written for coding agents that also read as a short summary of the conventions: [writing-database-queries](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.claude/skills/writing-database-queries), [implementing-dapper-queries](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.claude/skills/implementing-dapper-queries), [implementing-ef-core](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.claude/skills/implementing-ef-core). This page was checked against the code, not against them.
- **Contributing docs, migrations.** [The folder on GitHub](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/database-migrations). `edd.mdx` is the compatibility rule, `mssql.md` and `ef.md` are the how-to for each path.
- **Contributing docs, SQL style.** `docs/contributing/code-style/sql.md` in the same repo.

## Where the docs and the code disagree

| The docs say | The code says |
|---|---|
| Three migration phases, with a folder each, whose scripts are moved into `DbScripts` after they run | Two of the three folders hold only a placeholder: finalization since February 2024, transition since it was created in October 2023 |
| Scripts are "prefixed with the current date" | CI requires `YYYY-MM-DD_NN_Description.sql`, with a two-digit sequence number |
| `mssql.md` puts the finalization folder at `src/Migrator/DbScripts_finalization` | It is `util/Migrator/DbScripts_finalization`, which is also what `edd.mdx` in the same docs says |
| The local migration resource in Aspire is `run-db-migrations` | The resources are named `migrate-<engine>`, one per engine and a second `-selfhost` one for SQL Server |
| The migration docs (`mssql.md`, `edd.mdx`) do not mention editing a merged script | A workflow fails a check on any pull request that edits one |
| EF Core support "is still in beta and is not suitable for production databases" | The EF Core side has the same 60 repository classes, is migrated and tested in CI on four engines, and is the only implementation of most Secrets Manager repositories. (The docs sentence may still be the intent. The code does not say.) |

## Not checked

- **How the cloud runs migrations.** The pipeline is not in these repos.
- **Which engine the cloud sets.** That the cloud uses only SQL Server is an inference from the docs ("Bitwarden primarily stores data in MSSQL").
- **The order DbUp runs scripts in, and EF Core's history table.** Both are documented library behaviour. Neither library's code was read.
- **The SQL that EF Core produces.** No query was captured from a running server.
- **Whether the two paths differ in behaviour anywhere.** This page points at places where they could. It found no proven difference.
- **Running anything.** Every claim here comes from reading files. No migration or test was run for this page.

## Commits read

| Repo | Commit | Date |
|---|---|---|
| `bitwarden/server` | `98d3ed2bd` | 11 Dec 2026 |
| `bitwarden/clients` | `707d337e0a` | 11 Dec 2026 |
| `bitwarden/sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `bitwarden/contributing-docs` | `07fbe90` | 11 Dec 2026 |
