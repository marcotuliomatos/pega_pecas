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

    sealed class InstallStatus
    {
        public readonly string Stage, Detail;
        public readonly int Percent;

        public InstallStatus(string stage, string detail, int percent = -1)
        {
            Stage = stage;
            Detail = detail;
            Percent = percent;
        }

        public static InstallStatus Download(string stage, string file, long received, long total)
        {
            string amount = $"{received / 1048576.0:N1} MiB";
            if (total <= 0) return new InstallStatus(stage, $"{file} · {amount} recebidos");
            int percent = (int)Math.Min(100, received * 100.0 / total);
            return new InstallStatus(stage, $"{file} · {amount} de {total / 1048576.0:N1} MiB ({percent}%)", percent);
        }
    }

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
                    Text = "Pega Peças — Primeiro uso", Width = 540, AutoSize = true, ControlBox = false,
                    AutoScaleMode = AutoScaleMode.Font,
                    StartPosition = FormStartPosition.CenterScreen, FormBorderStyle = FormBorderStyle.FixedDialog
                })
                {
                    var layout = new TableLayoutPanel {
                        Dock = DockStyle.Top, AutoSize = true, Padding = new Padding(16), ColumnCount = 1
                    };
                    layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
                    var status = new Label { AutoSize = true, Text = "Preparando o primeiro uso..." };
                    var bar = new ProgressBar { Dock = DockStyle.Top, Style = ProgressBarStyle.Marquee };
                    var detail = new Label { Dock = DockStyle.Top, AutoEllipsis = true };
                    var elapsed = new Label { AutoSize = true };
                    layout.Controls.Add(status);
                    layout.Controls.Add(bar);
                    layout.Controls.Add(detail);
                    layout.Controls.Add(elapsed);
                    dialog.Controls.Add(layout);
                    var clock = Stopwatch.StartNew();
                    using (var timer = new System.Windows.Forms.Timer { Interval = 1000 })
                    {
                        timer.Tick += (sender, args) => elapsed.Text = $@"Tempo decorrido: {clock.Elapsed:hh\:mm\:ss}";
                        elapsed.Text = "Tempo decorrido: 00:00:00";
                        timer.Start();
                        Exception failure = null;
                        dialog.Shown += async (sender, args) => {
                            var progress = new Progress<InstallStatus>(update => {
                                status.Text = update.Stage;
                                detail.Text = update.Detail;
                                var style = update.Percent < 0 ? ProgressBarStyle.Marquee : ProgressBarStyle.Continuous;
                                if (bar.Style != style) bar.Style = style;
                                if (update.Percent >= 0) bar.Value = update.Percent;
                            });
                            try { await Task.Run(() => Install(progress)); }
                            catch (Exception ex) { failure = ex; }
                            finally { dialog.Close(); }
                        };
                        dialog.ShowDialog();
                        if (failure != null) throw failure;
                    }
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

    static void Install(IProgress<InstallStatus> progress)
    {
        Directory.CreateDirectory(Cache);
        using (var mutex = new Mutex(false, @"Local\PegaPecas-" + App.ManifestModule.ModuleVersionId))
        {
            progress.Report(new InstallStatus("Preparando o primeiro uso", "Aguardando acesso à pasta de instalação..."));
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
                    const string download = "1 de 4 · Baixando o WinPython";
                    progress.Report(new InstallStatus(download, "Conectando ao servidor..."));
                    var request = WebRequest.CreateHttp(RuntimeUrl);
                    using (var response = request.GetResponse())
                    using (var input = response.GetResponseStream())
                    using (var output = File.Create(archive))
                    {
                        byte[] buffer = new byte[81920];
                        long received = 0;
                        var refresh = Stopwatch.StartNew();
                        int count;
                        while ((count = input.Read(buffer, 0, buffer.Length)) > 0)
                        {
                            output.Write(buffer, 0, count);
                            received += count;
                            if (refresh.ElapsedMilliseconds >= 200)
                            {
                                progress.Report(InstallStatus.Download(download, "WinPython", received, response.ContentLength));
                                refresh.Restart();
                            }
                        }
                        progress.Report(InstallStatus.Download(download, "WinPython", received, response.ContentLength));
                    }
                    progress.Report(new InstallStatus("2 de 4 · Verificando o download", "Conferindo a integridade do WinPython..."));
                    using (var sha = SHA256.Create())
                    using (var input = File.OpenRead(archive))
                    {
                        var hash = BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "");
                        if (!hash.Equals(RuntimeSha256, StringComparison.OrdinalIgnoreCase))
                            throw new InvalidDataException("O download do WinPython falhou na verificação SHA-256.");
                    }
                    progress.Report(new InstallStatus("3 de 4 · Extraindo o WinPython", "Preparando o interpretador e os arquivos locais..."));
                    ZipFile.ExtractToDirectory(archive, stage);
                    File.Delete(archive);
                    string wheel = App.GetManifestResourceNames().Single(n => n.EndsWith(".whl"));
                    using (var input = App.GetManifestResourceStream(wheel))
                    using (var output = File.Create(Path.Combine(stage, wheel))) input.CopyTo(output);

                    const string dependencies = "4 de 4 · Instalando o Pega Peças";
                    progress.Report(new InstallStatus(dependencies, "Consultando as dependências..."));
                    string interpreter = Path.Combine(stage, PythonDir, "python.exe");
                    var install = new ProcessStartInfo(interpreter,
                        "-I -u -m pip --isolated --disable-pip-version-check install --no-input --progress-bar raw --only-binary=:all: " + wheel) {
                        WorkingDirectory = stage, UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true, RedirectStandardOutput = true
                    };
                    using (var pip = Process.Start(install))
                    {
                        var errors = pip.StandardError.ReadToEndAsync();
                        string package = "Pacote";
                        string line;
                        while ((line = pip.StandardOutput.ReadLine()) != null)
                        {
                            var parts = line.Trim().Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
                            if (parts.Length < 2) continue;
                            if (parts[0] == "Collecting" || parts[0] == "Downloading")
                            {
                                package = parts[1].Split('-')[0];
                                progress.Report(new InstallStatus(dependencies, $"Obtendo {package}..."));
                            }
                            else if (parts[0] == "Progress" && parts.Length == 4 &&
                                     long.TryParse(parts[1], out var received) && long.TryParse(parts[3], out var total))
                                progress.Report(InstallStatus.Download(dependencies, package, received, total));
                            else if (line.TrimStart().StartsWith("Installing collected packages:"))
                                progress.Report(new InstallStatus(dependencies, "Instalando os pacotes no computador..."));
                        }
                        string error = errors.GetAwaiter().GetResult();
                        pip.WaitForExit();
                        if (pip.ExitCode != 0) throw new IOException("Falha ao instalar as dependências.\n" + error);
                    }
                    File.Delete(Path.Combine(stage, wheel));
                    progress.Report(new InstallStatus(dependencies, "Concluindo a instalação para abrir o aplicativo..."));
                    Directory.Move(stage, Installation);
                }
                finally { if (Directory.Exists(stage)) Directory.Delete(stage, true); }
            }
            finally { mutex.ReleaseMutex(); }
        }
    }
}
