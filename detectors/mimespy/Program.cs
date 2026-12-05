// Detector adapter: mimespy (.NET, the tool under test).
//
// Usage:  mimespy <mode> <path>...     where mode is "spy" or "investigate".
// mimespy exposes two detection methods and we test both as separate voters:
//   spy         - fast header-based detection
//   investigate - full analysis (end-of-file verification + container
//                 disambiguation, e.g. docx vs plain zip)
//
// Prints ONE JSON object per line, the same contract every adapter uses
// (see detect_puremagic.py):
//     {"path","tool","mime","raw"}                          detection / abstain
//     {"path","tool","mime":null,"raw":null,"error":"..."}  failure
// mime = null means "no opinion"; vote.py/normalize.py decide abstention.
//
// Runs inside the container against the published build at /opt/mimespy-bin
// (see Containerfile). Both voters share PRONOM with siegfried, so exclude all
// three from mimespy's ground truth: vote --exclude mimespy-spy mimespy-investigate siegfried.

using System.Text.Json;
using MimeSpy;

if (args.Length < 1)
{
    Console.Error.WriteLine("usage: mimespy <spy|investigate> <path>...");
    return 2;
}

var mode = args[0];
var spy = new MimeSpy.MimeSpy();

// Pick the method under test. Both overloads take a seekable Stream at
// position 0 and return IReadOnlyList<Dossier>, best match first.
Func<Stream, IReadOnlyList<Dossier>> detect = mode switch
{
    "spy" => s => spy.Spy(s),
    "investigate" => s => spy.Investigate(s),
    _ => throw new ArgumentException($"unknown mode '{mode}' (expected spy|investigate)"),
};
var tool = $"mimespy-{mode}";

foreach (var path in args[1..])
    Console.WriteLine(JsonSerializer.Serialize(Detect(path, tool, detect)));

return 0;

static object Detect(string path, string tool, Func<Stream, IReadOnlyList<Dossier>> detect)
{
    try
    {
        using var fs = File.OpenRead(path);
        var results = detect(fs);
        if (results.Count == 0)
            return new { path, tool, mime = (string?)null, raw = (string?)null };
        // results[0] is mimespy's recommended answer (full matches first,
        // specific before generic).
        var d = results[0];
        var raw = $"{d.MimeType} name={d.Name} puid={d.Puid} match={d.Match} "
                  + $"ext={string.Join("|", d.Extensions)}";
        return new { path, tool, mime = d.MimeType, raw };
    }
    catch (Exception e)
    {
        return new { path, tool, mime = (string?)null, raw = (string?)null, error = e.Message };
    }
}
