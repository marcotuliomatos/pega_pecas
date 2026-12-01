using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class Launcher
{
    const string RuntimeUrl = "https://github.com/winpython/winpython/releases/download/2026-04/WinPython64-3.13.18.0dot.zip";
    const string RuntimeSha256 = "50c4f17809457e411c2db30959c8fb25a958ff3a6f624080044992809509bc37";
    const string PythonDir = @"WPy64-313180\python";
    static readonly Assembly App = typeof(Launcher).Assembly;
    static readonly string Cache = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Pega Pecas");
    static readonly string Installation = Path.Combine(Cache, App.ManifestModule.ModuleVersionId.ToString("N"));

    [STAThread]
    static int Main()
    {
        try
        {
            string python = Path.Combine(Installation, PythonDir, "pythonw.exe");
            if (!File.Exists(python))
            {
                Application.EnableVisualStyles();
                using (var dialog = new Form {
                    Text = "Pega Peças", Width = 470, Height = 120, ControlBox = false,
                    StartPosition = FormStartPosition.CenterScreen, FormBorderStyle = FormBorderStyle.FixedDialog
                })
                {
                    var status = new Label { Dock = DockStyle.Fill, Padding = new Padding(16) };
                    dialog.Controls.Add(status);
                    Exception failure = null;
                    dialog.Shown += async (sender, args) => {
                        var progress = new Progress<string>(message => status.Text = message);
                        try { await Task.Run(() => Install(progress)); }
                        catch (Exception ex) { failure = ex; }
                        finally { dialog.Close(); }
                    };
                    dialog.ShowDialog();
                    if (failure != null) throw failure;
                }
            }
            Process.Start(new ProcessStartInfo(python, "-I -m pega_pecas") {
                UseShellExecute = false, WorkingDirectory = Installation
            });
            return 0;
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Erro ao abrir o Pega Peças", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    static void Install(IProgress<string> progress)
    {
        Directory.CreateDirectory(Cache);
        using (var mutex = new Mutex(false, @"Local\PegaPecas-" + App.ManifestModule.ModuleVersionId))
        {
            progress.Report("Preparando o ambiente para o primeiro uso...");
            try { mutex.WaitOne(); }
            catch (AbandonedMutexException) { }
            try
            {
                if (File.Exists(Path.Combine(Installation, PythonDir, "pythonw.exe"))) return;
                string stage = Path.Combine(Cache, Guid.NewGuid().ToString("N"));
                Directory.CreateDirectory(stage);
                try
                {
                    string archive = Path.Combine(stage, "winpython.zip");
                    progress.Report("Baixando o WinPython...");
                    using (var client = new WebClient()) client.DownloadFile(RuntimeUrl, archive);
                    using (var sha = SHA256.Create())
                    using (var input = File.OpenRead(archive))
                    {
                        var hash = BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "");
                        if (!hash.Equals(RuntimeSha256, StringComparison.OrdinalIgnoreCase))
                            throw new InvalidDataException("O download do WinPython falhou na verificação SHA-256.");
                    }
                    ZipFile.ExtractToDirectory(archive, stage);
                    File.Delete(archive);
                    string wheel = App.GetManifestResourceNames().Single(n => n.EndsWith(".whl"));
                    using (var input = App.GetManifestResourceStream(wheel))
                    using (var output = File.Create(Path.Combine(stage, wheel))) input.CopyTo(output);

                    progress.Report("Instalando as dependências do Pega Peças...");
                    string interpreter = Path.Combine(stage, PythonDir, "python.exe");
                    var install = new ProcessStartInfo(interpreter,
                        "-I -m pip --isolated --disable-pip-version-check install --no-input --only-binary=:all: " + wheel) {
                        WorkingDirectory = stage, UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true
                    };
                    using (var pip = Process.Start(install))
                    {
                        string error = pip.StandardError.ReadToEnd();
                        pip.WaitForExit();
                        if (pip.ExitCode != 0) throw new IOException("Falha ao instalar as dependências.\n" + error);
                    }
                    File.Delete(Path.Combine(stage, wheel));
                    Directory.Move(stage, Installation);
                }
                finally { if (Directory.Exists(stage)) Directory.Delete(stage, true); }
            }
            finally { mutex.ReleaseMutex(); }
        }
    }
}
