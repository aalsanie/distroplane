package main

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestUpdateWhileWindowsReaderHoldsConfig(t *testing.T) {
	for _, outcome := range []string{"released", "changed", "cancelled"} {
		t.Run(outcome, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "config.json")
			staged := path + ".next"
			original := []byte("original")
			updateTestWrite(t, path, original)
			updateTestWrite(t, staged, []byte("updated"))
			reader, err := os.OpenFile(path, os.O_RDWR, 0)
			if err != nil {
				t.Fatal(err)
			}
			defer reader.Close()
			// The open handle allows the reviewed bytes to be read but denies rename.
			if err := os.Rename(staged, path); err == nil {
				t.Fatal("fixture did not deny rename")
			}
			ctx, cancel := context.WithCancel(context.Background())
			defer cancel()
			done := make(chan error, 1)
			go func() { done <- replaceReviewedConfig(ctx, staged, path, original) }()
			hold := 35 * time.Millisecond
			if outcome == "released" {
				hold = 750 * time.Millisecond
			}
			select {
			case err := <-done:
				t.Fatalf("returned before the reader released the configuration: %v", err)
			case <-time.After(hold):
			}
			switch outcome {
			case "changed":
				if _, err := reader.WriteAt([]byte("edited!!"), 0); err != nil {
					t.Fatal(err)
				}
			case "cancelled":
				cancel()
			}
			if err := reader.Close(); err != nil {
				t.Fatal(err)
			}
			err = <-done
			got := string(updateTestRead(t, path))
			switch outcome {
			case "released":
				if err != nil || got != "updated" {
					t.Fatalf("transient lock: contents=%q err=%v", got, err)
				}
			case "changed":
				if err == nil || got != "edited!!" {
					t.Fatalf("concurrent edit: contents=%q err=%v", got, err)
				}
			case "cancelled":
				if !errors.Is(err, context.Canceled) || got != string(original) {
					t.Fatalf("cancelled update: contents=%q err=%v", got, err)
				}
			}
		})
	}
}
