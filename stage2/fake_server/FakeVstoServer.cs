using System;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;

namespace FakeVstoServer
{
    internal static class Program
    {
        private static int Main(string[] args)
        {
            string screenStatus = args.Length > 0 ? args[0] : "1";
            TcpListener listener = new TcpListener(IPAddress.Loopback, 30000);
            listener.Start();
            Console.WriteLine("Fake VSTO server listening on 127.0.0.1:30000");
            TcpClient client = listener.AcceptTcpClient();
            Console.WriteLine("HiteAddIn connected: " + client.Client.RemoteEndPoint);
            NetworkStream stream = client.GetStream();
            string payload = "SlideShowBegin::C:\\Fake\\FakePresentation.pptx::10-1::" + screenStatus;
            string frame = "[length=" + payload.Length + "]" + payload;
            byte[] data = Encoding.UTF8.GetBytes(frame);
            stream.Write(data, 0, data.Length);
            stream.Flush();
            Console.WriteLine("Sent: " + frame);

            byte[] buf = new byte[4096];
            try
            {
                while (true)
                {
                    int n = stream.Read(buf, 0, buf.Length);
                    if (n == 0) break;
                    Console.WriteLine("Recv: " + Encoding.UTF8.GetString(buf, 0, n));
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine("Read stopped: " + ex.Message);
            }
            listener.Stop();
            return 0;
        }
    }
}
