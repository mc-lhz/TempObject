#include <windows.h>

static LRESULT CALLBACK WndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam)
{
    switch (msg)
    {
    case WM_PAINT:
    {
        PAINTSTRUCT ps;
        HDC hdc = BeginPaint(hWnd, &ps);
        RECT rc;
        GetClientRect(hWnd, &rc);
        DrawTextA(hdc, "WPS 放映窗口替身\r\n仅用于验证原 HiteAddIn 检测链路", -1, &rc, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        EndPaint(hWnd, &ps);
        return 0;
    }
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcA(hWnd, msg, wParam, lParam);
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE, LPSTR, int nCmdShow)
{
    WNDCLASSEXA wc = {};
    wc.cbSize = sizeof(wc);
    wc.style = CS_HREDRAW | CS_VREDRAW;
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInstance;
    wc.hCursor = LoadCursorA(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.lpszClassName = "Hiteclass";
    RegisterClassExA(&wc);

    HWND hWnd = CreateWindowExA(0, "Hiteclass", "WPS - [FakePresentation.pptx]",
        WS_OVERLAPPEDWINDOW, 80, 80, 960, 540,
        NULL, NULL, hInstance, NULL);
    if (!hWnd) return 1;
    ShowWindow(hWnd, nCmdShow);
    UpdateWindow(hWnd);

    HWND hWnd2 = CreateWindowExA(0, "Hiteclass", "WPS - [FakePresentation2.pptx]",
        WS_OVERLAPPEDWINDOW, 900, 80, 960, 540,
        NULL, NULL, hInstance, NULL);
    if (hWnd2) {
        ShowWindow(hWnd2, nCmdShow);
        UpdateWindow(hWnd2);
    }

    MSG msg;
    while (GetMessageA(&msg, NULL, 0, 0) > 0)
    {
        TranslateMessage(&msg);
        DispatchMessageA(&msg);
    }
    return 0;
}
