// Detector adapter: mimespy (.NET, the tool under test).
//
// Same contract as every adapter in ../ (see detect_puremagic.py): read file
// paths from argv, print ONE JSON object per line --
//     {"path","tool","mime","raw"}            on a detection or clean abstain
//     {"path","tool","mime":null,"raw":null,"error": "..."}   on failure
// mime = null means "no opinion" (abstention), never a vote for octet-stream;
// vote.py decides what counts as an abstention via normalize.py.
//
// Runs inside the container against the published build at /opt/mimespy-bin
// (see Containerfile). mimespy is COLLECTED like any detector but must be left
// OUT of its own ground truth: `./run.sh vote --exclude mimespy`.

using System.Text.Json;

const string Tool = "mimespy";

foreach (var path in args)
{
    object record;
    try
    {
        var (mime, raw) = Detect(path);
        record = new { path, tool = Tool, mime, raw };
    }
    catch (Exception e)
    {
        record = new { path, tool = Tool, mime = (string?)null, raw = (string?)null, error = e.Message };
    }
    Console.WriteLine(JsonSerializer.Serialize(record));
}

// ---------------------------------------------------------------------------
// The ONLY mimespy-specific code. Return (mime, raw-detail) for the file, or
// (null, null) to abstain. Replace the body with the real mimespy call once the
// package in mimespy.csproj restores -- everything above is the fixed adapter
// contract and does not change per detector. For example:
//
//     var result = MimeSpy.Detector.Detect(path);     // <- your real API
//     return result is null ? (null, null)
//                           : (result.MimeType, result.ToString());
// ---------------------------------------------------------------------------
static (string? mime, string? raw) Detect(string path)
{
    throw new NotImplementedException(
        "wire up the mimespy API here (see the comment above) and pin the "
        + "package version in mimespy.csproj");
}
