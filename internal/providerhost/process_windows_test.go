package providerhost

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestWindowsCleanupUsesOnlyTheSystemHelperAndEnvironment(t *testing.T) {
	t.Setenv("PATH", t.TempDir())
	t.Setenv("UNRELATED_PROVIDER_SECRET", "unused-test-canary")
	command, err := systemTaskkill(context.Background(), os.Getpid())
	if err != nil {
		t.Fatal(err)
	}
	if !filepath.IsAbs(command.Path) || !strings.EqualFold(filepath.Base(command.Path), "taskkill.exe") ||
		!strings.EqualFold(filepath.Dir(command.Path), command.Dir) {
		t.Fatalf("unexpected system helper %q in %q", command.Path, command.Dir)
	}
	if _, err := os.Stat(command.Path); err != nil {
		t.Fatal(err)
	}
	if len(command.Env) != 1 || !strings.EqualFold(command.Env[0], "SystemRoot="+filepath.Dir(command.Dir)) {
		t.Fatal("system helper inherited unrelated environment")
	}
}
